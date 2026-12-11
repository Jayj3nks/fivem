import "./utils-FqvtmpKf.js";
import { a as cache } from "./server.js";
// package/client/callback/index.ts
const pendingCallbacks = {};
const callbackTimeout = GetConvarInt("ox:callbackTimeout", 3e5);
onNet(`__ox_cb_${cache.resource}`, (key, ...args) => {
	if (!source) return;
	pendingCallbacks[key]?.(...args);
});
const eventTimers = {};
/** Checks the event cooldown and starts a new delay in milliseconds when allowed. */
function eventTimer(eventName, delay) {
	if (delay && delay > 0) {
		const currentTime = GetGameTimer();
		if ((eventTimers[eventName] || 0) > currentTime) return false;
		eventTimers[eventName] = currentTime + delay;
	}
	return true;
}
/** Requests a server callback response, or returns nothing while its millisecond cooldown is active. */
function triggerServerCallback(eventName, delay, ...args) {
	if (!eventTimer(eventName, delay)) return;
	let key;
	do
		key = `${eventName}:${Math.floor(Math.random() * (1e5 + 1))}`;
	while (pendingCallbacks[key]);
	emitNet(`ox_lib:validateCallback`, eventName, cache.resource, key);
	emitNet(`__ox_cb_${eventName}`, cache.resource, key, ...args);
	return new Promise((resolve, reject) => {
		pendingCallbacks[key] = (args) => {
			if (Array.isArray(args) && args[0] === "cb_invalid") reject(`callback '${eventName} does not exist`);
			resolve(args);
		};
		setTimeout(reject, callbackTimeout, `callback event '${key}' timed out`);
	}).finally(() => delete pendingCallbacks[key]);
}
export { triggerServerCallback };
