// Shared setup for index.html (players) and host.html (laptop).
// Paste your own values from Firebase: Project settings > Your apps > SDK setup and configuration.
// Make sure databaseURL is included (it's shown at the top of the Realtime Database page).

import { initializeApp } from "https://www.gstatic.com/firebasejs/10.12.2/firebase-app.js";
import { getDatabase } from "https://www.gstatic.com/firebasejs/10.12.2/firebase-database.js";

// Re-export the database helpers (ref, onValue, set, update, push, remove, ...) so pages import from one place.
export * from "https://www.gstatic.com/firebasejs/10.12.2/firebase-database.js";

// Your web app's Firebase configuration
const firebaseConfig = {
  apiKey: "AIzaSyA8yfkfWKuAtZrsWYRQeOMFg60sn97ARkk",
  authDomain: "ducks-amongus.firebaseapp.com",
  databaseURL: "https://ducks-amongus-default-rtdb.firebaseio.com",
  projectId: "ducks-amongus",
  storageBucket: "ducks-amongus.firebasestorage.app",
  messagingSenderId: "167070338297",
  appId: "1:167070338297:web:9a2ca661778fe8d9202628"
};


export const configured =
  Boolean(firebaseConfig.databaseURL) && !JSON.stringify(firebaseConfig).includes("PASTE_HERE");

export const db = configured ? getDatabase(initializeApp(firebaseConfig)) : null;

// Players get the first free color when they join and can change it in the lobby.
// file is the art in assets/colors/ (<file>.gif animated, <file>.png small still). Order matters:
// players store an index into this list.
export const PLAYER_COLORS = [
  { name: "Red", hex: "#c0181c", file: "red" },
  { name: "Blue", hex: "#2a1af0", file: "blue" },
  { name: "Green", hex: "#12a010", file: "green" },
  { name: "Pink", hex: "#f020e0", file: "pink" },
  { name: "Orange", hex: "#f86c10", file: "orange" },
  { name: "Yellow", hex: "#f8d81c", file: "yellow" },
  { name: "Black", hex: "#3a3a3a", file: "black" },
  { name: "White", hex: "#dcdcdc", file: "white" },
  { name: "Purple", hex: "#a018f0", file: "purple" },
  { name: "Brown", hex: "#5c341c", file: "brown" },
  { name: "Lime", hex: "#50f010", file: "lime" },
  { name: "Grey", hex: "#7c7c7c", file: "grey" },
];
export const colorOf = (i) => PLAYER_COLORS[(Number(i) || 0) % PLAYER_COLORS.length];

// Tasks. A task's QR code contains "task:<id>", e.g. "task:puzzle".
// The phone code for each one lives in index.html (TASK_UI).
// A task with `finish` happens in two places: do the first part at "task:<id>", then the
// player's task is "halfway" until they scan "task:<finish.id>" somewhere else to finish it.
export const TASKS = [
  { id: "puzzle", name: "Fix the duck puzzle" },
  { id: "ducks", name: "Count the ducks" },
  { id: "download", name: "Download data", finish: { id: "upload", name: "Upload data" } },
  { id: "dance", name: "Watch the duck dance" },
];
// Every task QR code spot: each task, plus the second spot of two-part tasks.
export const TASK_SPOTS = TASKS.flatMap((t) => [
  { id: t.id, name: t.name, task: t.id, step: t.finish ? 1 : 0 },
  ...(t.finish ? [{ id: t.finish.id, name: t.finish.name, task: t.id, step: 2 }] : []),
]);
// A player's task value is false (not started), "halfway" (two-part task, first part done) or true (done).
export const isDone = (value) => value === true;

// Sabotage fix stations. A station's QR code contains "fix:<id>", e.g. "fix:o2-a".
// A sabotage is fixed once every one of its stations has been scanned.
export const STATIONS = [
  { id: "lights", name: "Lights panel", sabotage: "lights" },
  { id: "o2-a", name: "O2 station A", sabotage: "o2" },
  { id: "o2-b", name: "O2 station B", sabotage: "o2" },
];
export const stationsFor = (type) => STATIONS.filter((s) => s.sabotage === type);

// Rooms on the map (assets/map.png). The host picks which room each task and station is in.
export const ROOMS = ["001", "113", "118", "222", "223", "225", "226", "3rd Floor Vent"];

// Shared game state lives at /game in the database. See CLAUDE.md for the full data model.
