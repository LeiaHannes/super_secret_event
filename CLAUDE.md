# Chuckleducks do Among Us: project notes

A real-life version of Among Us for a group of friends playing in person (e.g. around a house). Each player opens a website on their phone, joins with a username, and gets assigned crewmate or imposter. A host laptop runs the game. Physical elements (QR codes around the house, ESP32 buttons) tie into the game.

## Architecture

- **Hosting:** GitHub Pages (static files only, public repo). No server of our own.
- **Shared state:** Firebase Realtime Database (free Spark plan; stay on Spark so there's no billing). Every page subscribes to `/game` with `onValue` and re-renders on every change.
- **Cache busting.** GitHub Pages lets browsers cache files for 10 minutes. A new page with an old cached `firebase.js` fails to import and used to sit on "Connecting…" forever. So pages load `firebase.js?v=N` and `style.css?v=N`: **bump N in index.html, host.html and qr.html whenever firebase.js or style.css changes.** If index.html's module never starts, a plain fallback script shows "The page didn't load properly…" after 10s.
- **No build step.** Plain HTML/CSS/JS with ES modules. Firebase SDK v10.12.2 loaded from gstatic. QR scanning uses `html5-qrcode@2.3.8` from jsDelivr (global `Html5Qrcode`).
- **The host laptop is the referee.** Phones (and later ESP32s) write requests and their own actions; the host page makes shared decisions: assigning roles, starting the voting timer, counting votes, ejecting, detecting wins. **The host page must stay open during a game.**
- **Server time:** all timers use Firebase's clock (`.info/serverTimeOffset`, `now() = Date.now() + offset`) so phones agree.
- **Security is intentionally light.** Players are friends; cheating via the database isn't a concern. The Firebase `apiKey` is public by design (GitHub flagged it; that alert was a false positive). Current rules allow read/write only under `game`:
  ```json
  { "rules": { "game": { ".read": true, ".write": true } } }
  ```
  Full validation rules (only known fields, types, size limits) are a possible later step, once features settle. Any new field would need adding to them.

## Files

- `index.html`: the player page (phones). Screens: loading, setup (Firebase not configured), join, lobby, busy (game already running), role (main game screen), meeting, ended. Only one screen is visible at a time via the `hidden` attribute. Overlays outside `<main>`: sabotage `#alert`, `#task` (an open task), `#map`.
- `host.html`: the host page (laptop). Lobby roster, settings, room assignment, start/end controls, meeting/sabotage/task panels, and the referee logic.
- `qr.html`: printable QR codes for every task spot and fix station, labeled with what they are (task / part 1 or 2 of 2 / sabotage fix), their name, room, and the text they contain. The codes are fixed text (e.g. `task:puzzle`), so they never change and only need printing once (uses `qrcode-generator@1.4.4` from jsDelivr). Linked from the host page.
- `firebase.js`: Firebase config (real values pasted in), initializes the db, re-exports all `firebase-database` helpers, and exports `db`, `configured`, plus the shared game definitions: `PLAYER_COLORS` (`{ name, hex, file }`), `colorOf`, `TASKS` (a two-part task has `finish: { id, name }`), `TASK_SPOTS` (every task QR spot, including finish spots), `isDone` (only `true` counts as done), `STATIONS`, `stationsFor`, `ROOMS`.
- `style.css`: shared styles for both pages (dark theme, "duck yellow" buttons, `assets/background.jpg` starfield). The owner customizes styling themselves. Keep class names and ids stable, and don't restyle without being asked.
- `assets/`: web-ready art built from the owner's source folder `Among Us/` by `tools/build_assets.py` (Pillow; ffmpeg for the videos). Don't edit assets by hand; change the source art and re-run the script. `Among Us/` holds the originals (GIFs, pptx "maker" files, full-size videos) and is never changed by the script.
  - `colors/<color>.gif` (animated crewmate, 360px) and `.png` (small cutout still for lists and the color picker).
  - `buttons/<kill|report|emergency|o2|lights>.png` (still) and `.gif` (animation, played once on press).
  - `tasks/`: `puzzle/1-9.jpg` (row by row), `ducks.jpg` (renamed so the answer isn't in the file name), `download.mp4`, `dance.mp4`.
  - `map.png`, `background.jpg`.

Every `$("id")` in a script must have a matching element id in that page's HTML. A missing one throws and stops the whole module (this has already caused a bug once).

## Data model (`/game`)

```
game/
  status            "lobby" | "playing" | "ended"
  winner            "crewmates" | "imposters"           (when ended)
  winReason         "tasks" | "imposters-gone" | "outnumbered" | "o2"   (when ended)
  imposters         number of imposters (host setting)
  tasksPerPlayer    tasks each player gets (default 3, max TASKS.length)
  killCooldown      seconds (default 30)
  sabotageCooldown  seconds (default 60)
  o2Time            seconds to fix O2 before imposters win (default 60)
  votingTime        seconds (default 120)
  confirmEjects     bool, reveal ejected player's role (default true)
  rooms             { <task spot id or station id>: room name from ROOMS }   (host setting)
  sabotageReadyAt   server ms when imposters can sabotage again
  sabotage          { id, type: "o2" | "lights", by, startedAt,
                      endsAt (O2 only, set by host),
                      fixed: { stationId: playerId } }   or null
  meeting           { id, kind: "report" | "emergency", by, startedAt,
                      phase: "voting" | "results", votingEndsAt,
                      votes: { voterId: targetId | "skip" },
                      result: { reason: "ejected" | "tie" | "skipped",
                                counts: { id: n }, skips, ejected,
                                ejectedName, ejectedRole } }      or null
  players/
    <pushId>        { name, color (index into PLAYER_COLORS), joinedAt,
                      role: "crewmate" | "imposter", killReadyAt,
                      dead, diedAt, ejected,
                      tasks: { taskId: false | "halfway" | true },   (assigned at start; "halfway" = two-part task, part 1 done)
                      emergencyUsed }
```

Phones store their own player id in localStorage (`crewnight-player-id`), so a refresh or sleep rejoins the same player. If their record disappears (kicked/reset), they forget the id and return to join. Tabs in the same browser share one player id.

## What's implemented

**Joining and lobby**
- The join page is deliberately plain and says nothing about the game: `style.css` is linked with `media="not all"` and `show()` switches it on only for screens a joined player sees (`PLAIN` in index.html lists the plain ones). The tab title is "Join" until then.
- Name entry (max 16 chars, case-insensitive duplicates blocked), least-used color auto-assigned, live lobby list, leave button.
- Color picker in the lobby: 12 crewmate colors, shareable (several players can pick the same color, so there's no player limit; names tell them apart). The player's animated crewmate shows above it. Lists everywhere use the small crewmate stills (`.avatar`).
- Host: live roster with remove (✕), imposter count stepper (max `floor((n-1)/2)`), minimum 3 players (`MIN_PLAYERS` in host.html), "Reset players".

**Roles**
- Host shuffles and writes all roles in one multi-path update.
- Role is hidden behind a "Show role" toggle. `body[data-reveal="crewmate|imposter"]` is set while it's showing (the role shows on the normal space background; the attribute is there for styling). Imposters see their partners.

**Main game screen (same for crewmates and imposters, so nothing gives imposters away)**
- Crew task bar at the top (crewmates' tasks only, dead ones included), then the QR scanner, "Your tasks" list with rooms, and a Map button (map image plus the player's task rooms).
- QR scanner (rear camera). It only runs while that screen is visible with no task/map open, and stops on sleep/app switch/meeting. A "Turn on camera" fallback appears if it fails. Camera requires HTTPS, so it works on GitHub Pages but not via a laptop's LAN IP.
- QR formats: `task:<id>` (ids in `TASK_SPOTS`: task ids plus finish spots like `upload`) and `fix:<station>` (ids in `STATIONS`). `handleCode` in index.html routes them. Same code is debounced for 3s.
- Picture buttons (`.art-btn`, `data-art`): a still shows normally; pressing plays the GIF once (a fresh blob URL each time restarts it), then the action runs. `ART_MS` holds each animation's length.
- "Report body" (animation, confirm, then creates a meeting and clears any sabotage), "Emergency" (one per player per game, not during a sabotage; sets `emergencyUsed`), and "I'm dead" (confirm, then sets `dead`; for imposters it shows a private "imposters can't be killed" alert instead).
- Dead players keep the scanner (ghosts still do tasks) but lose Report / Emergency / I'm dead and see a dead banner. `body[data-dead]` is set. Ghosts can't fix sabotages.

**Tasks**
- At start the host gives every player (imposters too, so they can fake) a random `tasksPerPlayer` tasks out of `TASKS`. Scanning a task that isn't yours, or one that's done, just shows a message.
- A task opens in the `#task` overlay; `TASK_UI` in index.html holds each one. Leaving it (or a meeting starting) resets it. Finishing writes `players/<me>/tasks/<id>: true`.
  - `puzzle`: 3x3 shuffled pieces, tap two to swap.
  - `ducks`: type how many ducks are in the picture (`DUCK_COUNT` = 15; the goose doesn't count).
  - `download`, `dance`: watch the video to the end (no controls, so no skipping; "Keep going" if it pauses).
  - `download` is two-part (`finish: upload`): after the video, a popup says to go scan "Upload data" in its room, and the task is saved as `"halfway"`. The player can do other tasks meanwhile; the task list shows "now upload data" with the upload room. Scanning `task:upload` finishes it (scanning it first says to download first). Halfway doesn't fill the task bar.
- The host assigns each task and fix station a room (`game/rooms`), shown on phones and on `qr.html`.

**Imposter controls** (inside the hidden role card; living imposters only)
- Kill button: only starts the kill cooldown (`killReadyAt`) and plays its animation. The kill itself happens physically; the victim then taps "I'm dead".
- Sabotage buttons: O2 and Lights. Only one sabotage at a time, shared cooldown, disabled during meetings. The sabotage starts when the button animation ends.
- At game start, imposters begin on a full kill cooldown, and sabotage unlocks after one sabotage cooldown.

**Sabotage alerts**
- Every phone, imposters included, gets a flashing red popup with the title, instructions (`SABOTAGES` in index.html), each fix station with its room and whether it's fixed, and the O2 countdown. It vibrates on Android. After "Got it", a red banner and a pulsing red border (`body[data-sabotage]`) stay until fixed.
- Fixing: living players scan the station QR codes (`fix:lights`; O2 needs both `fix:o2-a` and `fix:o2-b`, by anyone). Phones record it in `sabotage/fixed` with a transaction; the host clears the sabotage once every station is fixed and restarts the cooldown. The host's "Mark fixed" stays as a backup.
- O2 deadline: the host fills in `sabotage.endsAt` (`o2Time`). If O2 isn't fixed in time, imposters win. Lights has no deadline.
- A meeting (report, phone emergency, or ESP32) ends any sabotage; the host's referee clears it when it starts the voting timer.

**Meetings and voting**
- A meeting only needs `{ id, kind, by, startedAt }`. The host's referee fills in `phase: "voting"` and `votingEndsAt`. This is deliberate so an ESP32 can call a meeting with one simple write.
- Living players vote on their phones: select a player or "Skip vote", then confirm. Votes are final and written via `runTransaction` (only into the same, still-open meeting). Votes are anonymous; everyone sees who has voted, not for whom. Dead players can't vote.
- Voting ends when all living players have voted, when the timer expires, or when the host presses "End voting now". Counting: most votes is ejected. A tie, or skips ≥ the top count, means no ejection. Non-voters count as skips.
- Results show on all phones and on the host. "End meeting" (host) clears the meeting, resets living imposters' kill cooldowns, and restarts the sabotage cooldown. Meetings also end any active sabotage.

**Winning**
- Host checks whenever no meeting is active: crew wins if no living imposters, or if every crewmate task is done; imposters win if living imposters ≥ living crewmates, or O2 runs out. It sets `status: "ended"`, `winner` and `winReason`.
- Phones show the winner, why, whether *you* won, and who the imposters were (`body[data-winner]`). Host shows the same, with "Back to lobby" (keeps players, clears round data via `roundReset`).
- Host's "Show roles" toggle (hidden by default, since the laptop may be visible to the room) reveals roles, dead/ejected tags and alive counts.

## Goals / next up

1. ~~Tasks via QR codes~~ (done). Add a task by adding it to `TASKS` in firebase.js, a `TASK_UI` entry in index.html, and its art to `Among Us/` + `tools/build_assets.py`.
2. ~~Fixing sabotages physically~~ (done with QR codes). An ESP32 could fix one by writing `game/sabotage/fixed/<station>` the same way.
3. **ESP32 emergency meeting button.** (Phones already have a one-per-game emergency button.) The ESP32 writes to Firebase over HTTPS via the REST API (e.g. PUT `<databaseURL>/game/meeting.json` with `{ id, kind: "emergency", by: "button", startedAt: {".sv": "timestamp"} }`). It must only do this when `status` is `"playing"` and there's no meeting. The host referee handles the rest. Optionally it streams game state to light LEDs (available / cooldown / meeting). Needs 2.4 GHz Wi-Fi without a captive portal. Wi-Fi password goes in a git-ignored `secrets.h`, never in the public repo. Game rules (cooldowns, meeting limits) should be enforced in host.html, not on the ESP32. Note: pages currently show `players[by]?.name || "someone"` for the caller, so `by: "button"` displays as "someone".
4. **More sabotages** later (e.g. reactor, possibly with ESP32 hardware like a buzzer that two people must press to fix).
5. Possible later: discussion time before voting opens, optional non-anonymous voting, emergency-meeting limits per player, Firebase validation rules.

## Testing notes

- Run a local server (VS Code Live Server, or `python3 -m http.server`). Opening the files directly fails because of ES modules. Phones on the same Wi-Fi can use the laptop's IP, but the camera only works over HTTPS (GitHub Pages) or localhost.
- Local and live versions share the same Firebase database (same game).
- Use separate devices/browsers/private windows for multiple players. Lower `MIN_PLAYERS` and the cooldowns for quick testing.
- Assets: `python tools/build_assets.py [path-to-ffmpeg]` rebuilds `assets/` from `Among Us/`.

## House rules (not enforced in code)

- When killed, a player stays where they fell until their body is reported.
- Dead players don't talk.
