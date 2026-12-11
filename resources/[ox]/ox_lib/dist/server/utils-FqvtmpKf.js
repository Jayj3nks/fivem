// \0rolldown/runtime.js
var __create = Object.create;
var __defProp = Object.defineProperty;
var __name = (target, value) => __defProp(target, "name", {
	value,
	configurable: true
});
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __getProtoOf = Object.getPrototypeOf;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __commonJSMin = (cb, mod) => () => (mod || (cb((mod = { exports: {} }).exports, mod, mod.exports), cb = null), mod.exports);
var __exportAll = (all, flags) => {
	let target = Object.setPrototypeOf({}, null);
	for (var name in all) __defProp(target, name, {
		get: all[name],
		enumerable: true
	});
	if (!(flags & 1)) __defProp(target, Symbol.toStringTag, { value: "Module" });
	return flags & 2 ? target : Object.preventExtensions(target);
};
var __copyProps = (to, from, except, desc) => {
	if (from && typeof from === "object" || typeof from === "function") for (var keys = __getOwnPropNames(from), i = 0, n = keys.length, key; i < n; i++) {
		key = keys[i];
		if (!__hasOwnProp.call(to, key) && key !== except) __defProp(to, key, {
			get: ((k) => from[k]).bind(null, key),
			enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable
		});
	}
	return to;
};
var __toESM = (mod, isNodeMode, target) => (target = mod != null ? __create(__getProtoOf(mod)) : {}, __copyProps(isNodeMode || !mod || !mod.__esModule || !__hasOwnProp.call(mod, "default") ? __defProp(target, "default", {
	value: mod,
	enumerable: true
}) : target, mod));
// package/common/utils.ts
const context = IsDuplicityVersion() ? "server" : "client";
/**
* Creates a promise that will be resolved after `ms`.
*/
function sleep(ms) {
	return new Promise((resolve) => setTimeout(resolve, ms));
}
/**
* Waits for a value to be returned from the given function.
*
* The predicate is checked repeatedly until it returns something
* that isn't `null` or `undefined`, and the promise is resolved with that value.
*
* If a timeout is given and the time runs out, the promise is rejected instead.
* @param options A `number` representing how many milliseconds to wait before rejecting the promise, or an object specifying the timeout and interval.
*/
function waitFor(predicate, options) {
	const timeout = typeof options === "number" ? options : options.timeout ?? 0;
	const interval = typeof options === "number" ? 0 : options.interval ?? 0;
	let settled = false;
	let pollTimer;
	let timeoutTimer;
	const { promise, resolve, reject } = Promise.withResolvers();
	if (timeout) timeoutTimer = setTimeout(() => {
		settled = true;
		reject(/* @__PURE__ */ new Error(`Failed to resolve before ${timeout}ms timeout`));
	}, timeout);
	(async function check() {
		if (settled) return;
		try {
			const response = await predicate();
			if (settled) return;
			if (response != null) {
				settled = true;
				resolve(response);
				return;
			}
			pollTimer = setTimeout(check, interval);
		} catch (err) {
			if (settled) return;
			settled = true;
			reject(err);
		}
	})();
	return promise.finally(() => {
		if (pollTimer) clearTimeout(pollTimer);
		if (timeoutTimer) clearTimeout(timeoutTimer);
	});
}
export { __exportAll as a, __commonJSMin as i, sleep as n, __name as o, waitFor as r, __toESM as s, context as t };
