import { a as __exportAll, i as __commonJSMin, n as sleep, r as waitFor, s as __toESM, t as context } from "./utils-FqvtmpKf.js";
import { t as Ped } from "./Ped-YzIToObr.js";
import { n as uuid, t as GameEntity } from "./Entity-GACiRVmz.js";
import { DatabaseSync } from "node:sqlite";
// package/common/cache/index.ts
const cacheEvents = {};
const cache = new Proxy({
	resource: GetCurrentResourceName(),
	game: GetGameName()
}, { 
/** Lazily subscribes to cache updates and reads the initial value from ox_lib. */
get(target, key) {
	const result = key ? target[key] : target;
	if (result !== void 0) return result;
	cacheEvents[key] = [];
	AddEventHandler(`ox_lib:cache:${key}`, (value) => {
		const oldValue = target[key];
		cacheEvents[key].forEach((cb) => cb(value, oldValue));
		target[key] = value;
	});
	target[key] = exports.ox_lib.cache(key) ?? false;
	return target[key];
} });
// src/common/utils.ts
console.debug = (...data) => console.log(`^5${data.map((value) => value && typeof value === "object" && JSON.stringify(value, null, 2) || value)}^0`);
function LoadFile(path) {
	path = path.replace("public/", "dist/");
	const file = LoadResourceFile(cache.resource, path);
	if (!file) throw new Error(`Failed to load file "${path}" (file not found)`);
	switch (path.slice(path.lastIndexOf(".") + 1)) {
		case "js": return new Function(file)();
		case "json": return JSON.parse(file);
	}
	throw new Error(`Failed to load file "${path}" (invalid extension type)`);
}
LoadFile("public/config.json");
// package/node_modules/.store/fast-printf@1.6.10/node_modules/fast-printf/dist/src/boolean.js
var require_boolean = /* @__PURE__ */ __commonJSMin(((exports) => {
	Object.defineProperty(exports, "__esModule", { value: true });
	exports.boolean = void 0;
	/**
	* Copy function from deprecated `boolean` npm package v3.2.0 to avoid breaking changes.
	*
	* @see https://www.npmjs.com/package/boolean?activeTab=code
	*/
	const boolean = function(value) {
		switch (Object.prototype.toString.call(value)) {
			case "[object String]": return [
				"true",
				"t",
				"yes",
				"y",
				"on",
				"1"
			].includes(value.trim().toLowerCase());
			case "[object Number]": return value.valueOf() === 1;
			case "[object Boolean]": return value.valueOf();
			default: return false;
		}
	};
	exports.boolean = boolean;
}));
// package/node_modules/.store/fast-printf@1.6.10/node_modules/fast-printf/dist/src/tokenize.js
var require_tokenize = /* @__PURE__ */ __commonJSMin(((exports) => {
	Object.defineProperty(exports, "__esModule", { value: true });
	exports.tokenize = void 0;
	const TokenRule = /(?:%(?<flag>([+0-]|-\+))?(?<width>\d+)?(?<position>\d+\$)?(?<precision>\.\d+)?(?<conversion>[%BCESb-iosux]))|(\\%)/g;
	const tokenize = (subject) => {
		let matchResult;
		const tokens = [];
		let argumentIndex = 0;
		let lastIndex = 0;
		let lastToken = null;
		while ((matchResult = TokenRule.exec(subject)) !== null) {
			if (matchResult.index > lastIndex) {
				lastToken = {
					literal: subject.slice(lastIndex, matchResult.index),
					type: "literal"
				};
				tokens.push(lastToken);
			}
			const match = matchResult[0];
			lastIndex = matchResult.index + match.length;
			if (match === "\\%" || match === "%%") {
				if (lastToken && lastToken.type === "literal") lastToken.literal += "%";
				else {
					lastToken = {
						literal: "%",
						type: "literal"
					};
					tokens.push(lastToken);
				}
			} else if (matchResult.groups) {
				lastToken = {
					conversion: matchResult.groups.conversion,
					flag: matchResult.groups.flag || null,
					placeholder: match,
					position: matchResult.groups.position ? Number.parseInt(matchResult.groups.position, 10) - 1 : argumentIndex++,
					precision: matchResult.groups.precision ? Number.parseInt(matchResult.groups.precision.slice(1), 10) : null,
					type: "placeholder",
					width: matchResult.groups.width ? Number.parseInt(matchResult.groups.width, 10) : null
				};
				tokens.push(lastToken);
			}
		}
		if (lastIndex <= subject.length - 1) {
			if (lastToken && lastToken.type === "literal") lastToken.literal += subject.slice(lastIndex);
			else tokens.push({
				literal: subject.slice(lastIndex),
				type: "literal"
			});
		}
		return tokens;
	};
	exports.tokenize = tokenize;
}));
// package/node_modules/.store/fast-printf@1.6.10/node_modules/fast-printf/dist/src/createPrintf.js
var require_createPrintf = /* @__PURE__ */ __commonJSMin(((exports) => {
	Object.defineProperty(exports, "__esModule", { value: true });
	exports.createPrintf = void 0;
	const boolean_1 = require_boolean();
	const tokenize_1 = require_tokenize();
	const formatDefaultUnboundExpression = (_subject, token) => {
		return token.placeholder;
	};
	const createPrintf = (configuration) => {
		var _a;
		const padValue = (value, width, flag) => {
			if (flag === "-") return value.padEnd(width, " ");
			else if (flag === "-+") return ((Number(value) >= 0 ? "+" : "") + value).padEnd(width, " ");
			else if (flag === "+") return ((Number(value) >= 0 ? "+" : "") + value).padStart(width, " ");
			else if (flag === "0") return value.padStart(width, "0");
			else return value.padStart(width, " ");
		};
		const formatUnboundExpression = (_a = configuration === null || configuration === void 0 ? void 0 : configuration.formatUnboundExpression) !== null && _a !== void 0 ? _a : formatDefaultUnboundExpression;
		const cache = {};
		return (subject, ...boundValues) => {
			let tokens = cache[subject];
			if (!tokens) tokens = cache[subject] = (0, tokenize_1.tokenize)(subject);
			let result = "";
			for (const token of tokens) if (token.type === "literal") result += token.literal;
			else {
				let boundValue = boundValues[token.position];
				if (boundValue === void 0) result += formatUnboundExpression(subject, token, boundValues);
				else if (token.conversion === "b") result += (0, boolean_1.boolean)(boundValue) ? "true" : "false";
				else if (token.conversion === "B") result += (0, boolean_1.boolean)(boundValue) ? "TRUE" : "FALSE";
				else if (token.conversion === "c") result += boundValue;
				else if (token.conversion === "C") result += String(boundValue).toUpperCase();
				else if (token.conversion === "i" || token.conversion === "d") {
					boundValue = String(Math.trunc(boundValue));
					if (token.width !== null) boundValue = padValue(boundValue, token.width, token.flag);
					result += boundValue;
				} else if (token.conversion === "e") result += Number(boundValue).toExponential();
				else if (token.conversion === "E") result += Number(boundValue).toExponential().toUpperCase();
				else if (token.conversion === "f") {
					if (token.precision !== null) boundValue = Number(boundValue).toFixed(token.precision);
					if (token.width !== null) boundValue = padValue(String(boundValue), token.width, token.flag);
					result += boundValue;
				} else if (token.conversion === "o") result += (Number.parseInt(String(boundValue), 10) >>> 0).toString(8);
				else if (token.conversion === "s") {
					if (token.width !== null) boundValue = padValue(String(boundValue), token.width, token.flag);
					result += boundValue;
				} else if (token.conversion === "S") {
					if (token.width !== null) boundValue = padValue(String(boundValue), token.width, token.flag);
					result += String(boundValue).toUpperCase();
				} else if (token.conversion === "u") result += Number.parseInt(String(boundValue), 10) >>> 0;
				else if (token.conversion === "x") {
					boundValue = (Number.parseInt(String(boundValue), 10) >>> 0).toString(16);
					if (token.width !== null) boundValue = padValue(String(boundValue), token.width, token.flag);
					result += boundValue;
				} else throw new Error("Unknown format specifier.");
			}
			return result;
		};
	};
	exports.createPrintf = createPrintf;
}));
// package/common/locale/index.ts
var import_printf = (/* @__PURE__ */ __commonJSMin(((exports) => {
	Object.defineProperty(exports, "__esModule", { value: true });
	exports.printf = exports.createPrintf = void 0;
	const createPrintf_1 = require_createPrintf();
	Object.defineProperty(exports, "createPrintf", {
		enumerable: true,
		get: function() {
			return createPrintf_1.createPrintf;
		}
	});
	exports.printf = (0, createPrintf_1.createPrintf)();
})))();
const dict = {};
const path = GetResourceMetadata(cache.resource, "locales_path", 0) || "locales";
/** Flattens nested locale keys into dot-separated paths in the target dictionary. */
function flattenDict(source, target, prefix) {
	for (const key in source) {
		const fullKey = prefix ? `${prefix}.${key}` : key;
		const value = source[key];
		if (typeof value === "object") flattenDict(value, target, fullKey);
		else target[fullKey] = String(value);
	}
	return target;
}
/** Formats a translation with printf arguments, or returns the key when unavailable. */
function locale(str, ...args) {
	const lstr = dict[str];
	if (!lstr) return str;
	if (lstr) {
		if (typeof lstr !== "string") return lstr;
		if (args.length > 0) return (0, import_printf.printf)(lstr, ...args);
		return lstr;
	}
	return str;
}
/** Reads and parses a locale JSON file from this resource. */
function loadLocale(key) {
	const data = LoadResourceFile(cache.resource, `${path}/${key}.json`);
	if (!data) console.warn(`could not load '${path}/${key}.json'`);
	return JSON.parse(data) || {};
}
/**
* Loads English translations, overlays the selected language, and expands locale references.
* @deprecated Locale initialization runs automatically when this module is imported.
*/
const initLocale = (key) => {
	const lang = key || exports.ox_lib.getLocaleKey();
	let locales = loadLocale("en");
	if (lang !== "en") Object.assign(locales, loadLocale(lang));
	const flattened = flattenDict(locales, {});
	for (let [k, v] of Object.entries(flattened)) {
		if (typeof v === "string") {
			const regExp = /* @__PURE__ */ new RegExp(/\$\{([^}]+)\}/g);
			const matches = v.match(regExp);
			if (matches) for (const match of matches) {
				if (!match) break;
				let locale = flattened[match.substring(2, match.length - 1)];
				if (locale) v = v.replace(match, locale);
			}
		}
		dict[k] = v;
	}
};
initLocale();
/** Creates a translation helper whose keys are derived from a nested locale type. */
function createLocales() {
	return (key, ...args) => locale(key, ...args);
}
// src/common/locale.ts
const Locale = createLocales();
// package/common/game/Player/index.ts
var Player_exports = /* @__PURE__ */ __exportAll({ Player: () => Player });
const isServer = context === "server";
const stateChangeHandlers = /* @__PURE__ */ new Map();
let User$1;
let Character$1;
if (isServer) (async () => {
	({User: User$1, Character: Character$1} = await import("./remote-class-D9jSi8j1.js"));
})();
/** Dispatches player state changes with the new value and the previous bag value. */
function triggerStateChangeHandlers(bag, key, value) {
	if (!bag.startsWith("player:")) return;
	const playerId = GetPlayerFromStateBagName(bag);
	if (isServer ? playerId <= 0 : playerId < 0) return;
	const serverId = isServer ? playerId : GetPlayerServerId(playerId);
	if (serverId <= 0 || bag !== `player:${serverId}`) return;
	const handlers = stateChangeHandlers.get(key);
	if (!handlers) return;
	const player = Player.fromId(serverId);
	const old = GetStateBagValue(bag, key);
	for (const subscription of handlers.subscriptions.values()) subscription.cb(player, key, value, old);
}
var Player = class Player extends Ped {
	type = "Player";
	/** The player's server id. */
	netId;
	static Local = isServer ? null : this.fromId(-1);
	/**
	* Gets or creates a player by server ID, even out of scope.
	* `-1` selects the local client player or first server player.
	*/
	static fromId(netId) {
		if (netId === -1) netId = isServer ? Number(GetPlayerFromIndex(0)) : GetPlayerServerId(PlayerId());
		const cached = Player.getCache().get(netId)?.deref();
		if (cached) return cached;
		const player = new Player(netId);
		Player.cacheInstance(netId, player);
		return player;
	}
	/** Subscribes to a player state key and returns an unsubscribe function. */
	static on(key, handler) {
		let handlers = stateChangeHandlers.get(key);
		if (!handlers) {
			handlers = {
				cookie: AddStateBagChangeHandler(key, "", triggerStateChangeHandlers),
				subscriptions: /* @__PURE__ */ new Set()
			};
			stateChangeHandlers.set(key, handlers);
		}
		const subscription = { cb: handler };
		handlers.subscriptions.add(subscription);
		return () => {
			if (!handlers.subscriptions.delete(subscription) || handlers.subscriptions.size) return;
			RemoveStateBagChangeHandler(handlers.cookie);
			stateChangeHandlers.delete(key);
		};
	}
	/**
	* @see {@link Player.fromId}
	* @internal
	* Creates a new Player reference from a player's server id. A value of `-1` references the local player or first player on the server.
	*/
	constructor(netId) {
		if (netId === -1) netId = isServer ? Number(GetPlayerFromIndex(0)) : GetPlayerServerId(PlayerId());
		super(0);
		this.netId = netId;
		this.setHandle(isServer ? GetPlayerPed(netId) : 0);
	}
	/** The server ID on the server or current player index on the client. */
	get playerId() {
		return isServer ? this.netId : GetPlayerFromServerId(this.netId);
	}
	/** The player ped's script handle, or 0 while out of scope. */
	get handle() {
		if (isServer) return super.handle;
		const playerId = this.playerId;
		return playerId >= 0 ? GetPlayerPed(playerId) : 0;
	}
	/** Returns a remote class proxy for the player's user. */
	getUser() {
		return User$1?.fromId(this.get("ox_user_id"));
	}
	/** Returns a remote class proxy for the player's current character. */
	getCharacter() {
		return Character$1?.fromId(this.get("ox_char_id"));
	}
	/** Streams and applies a model to the local player. Server calls return immediately. */
	async setModel(model) {
		if (isServer || this.playerId !== Player.Local.playerId) return;
		const { requestModel } = await import("./streaming-Cuw7nJ2T.js");
		const hash = await requestModel(model);
		SetPlayerModel(this.playerId, hash);
		SetModelAsNoLongerNeeded(hash);
	}
	/** Returns the player's server routing bucket or its client state bag value. */
	getRoutingBucket() {
		return isServer ? GetPlayerRoutingBucket(this.playerId) : this.get("bucket") ?? 0;
	}
	/** Sets and replicates the player's routing bucket on the server. */
	setRoutingBucket(bucket) {
		if (!isServer) return;
		SetPlayerRoutingBucket(this.playerId, bucket);
	}
};
// package/common/exports.ts
function cfxExport(exportName, fn) {
	on(`__cfx_export_ox_lib_${exportName}`, (setCB) => setCB(fn));
}
// package/common/remote-class.ts
const remoteExport = "__remote_class";
const providers = /* @__PURE__ */ new Map();
const consumerBindings = /* @__PURE__ */ new WeakMap();
const providerMetadata = /* @__PURE__ */ new WeakMap();
const instanceRegistry = new FinalizationRegistry(({ cache, id, ref }) => {
	const instances = cache.deref();
	if (instances?.get(id) === ref) instances.delete(id);
});
function getProviderMetadata(prototype) {
	let metadata = providerMetadata.get(prototype);
	if (!metadata) {
		metadata = {
			methods: /* @__PURE__ */ new Set(),
			properties: /* @__PURE__ */ new Set(),
			statics: {
				methods: /* @__PURE__ */ new Set(),
				properties: /* @__PURE__ */ new Set()
			},
			instances: /* @__PURE__ */ new Map()
		};
		providerMetadata.set(prototype, metadata);
	}
	return metadata;
}
function normalizeId(id) {
	if (typeof id === "string" && id.length > 0 || typeof id === "number" && Number.isFinite(id)) return String(id);
	throw new TypeError("A remote identifier must be a non-empty string or a finite number.");
}
function internInstance(instances, id, create) {
	const previousRef = instances.get(id);
	const cached = previousRef?.deref();
	if (cached) return cached;
	if (previousRef) {
		instances.delete(id);
		instanceRegistry.unregister(previousRef);
	}
	const instance = create();
	const cachedByFactory = instances.get(id)?.deref();
	if (cachedByFactory) return cachedByFactory;
	const ref = new WeakRef(instance);
	instances.set(id, ref);
	instanceRegistry.register(instance, {
		cache: new WeakRef(instances),
		id,
		ref
	}, ref);
	return instance;
}
function Remote(...args) {
	if (args[0] === "id") return (target, key, descriptor) => exposeMember(target, key, descriptor, true);
	exposeMember(...args);
}
function exposeMember(target, key, descriptor, identifier = false) {
	const isStatic = typeof target === "function";
	const isMethod = typeof descriptor?.value === "function";
	const metadata = getProviderMetadata(isStatic ? target.prototype : target);
	if (identifier) {
		if (isStatic || isMethod) throw new TypeError("@Remote('id') requires an instance property.");
		if (metadata.identifier !== void 0 && metadata.identifier !== key) throw new TypeError("A remote class can only declare one identifier.");
		metadata.identifier = key;
	}
	if (descriptor?.set && !descriptor.get) throw new TypeError(`Remote property '${key}' requires a getter.`);
	const members = isStatic ? metadata.statics : metadata;
	(isMethod ? members.methods : members.properties).add(key);
}
/** Base class for classes that expose methods and properties to other resources. */
var RemoteClassProvider = class {
	static resource = "";
	/** Looks up an instance by ID. Override this to load missing instances. */
	static fromId(id) {
		return this.getCached(id);
	}
	static getCached(id) {
		return getProviderMetadata(this.prototype).instances.get(normalizeId(id))?.deref();
	}
	static intern(id, create) {
		return internInstance(getProviderMetadata(this.prototype).instances, normalizeId(id), create);
	}
	/** Registers the provider for remote access. */
	static register(name = this.name) {
		const { identifier, methods, properties } = getProviderMetadata(this.prototype);
		if (identifier === void 0 && (methods.size || properties.size)) throw new Error(`${name} requires an @Remote('id') property to expose instance members.`);
		if (!providers.size) globalThis.exports(remoteExport, dispatchRemoteRequest);
		providers.set(name, this);
	}
};
function resolveInstance(provider, metadata, name, id) {
	const { identifier, instances } = metadata;
	if (identifier === void 0) throw new Error(`${name} does not expose instances.`);
	const key = normalizeId(id);
	return internInstance(instances, key, () => {
		const instance = provider.fromId(key);
		if (!instance) throw new Error(`${name} instance '${key}' not found.`);
		if (normalizeId(Reflect.get(instance, identifier)) !== key) throw new Error(`${name} returned a different identifier for '${key}'.`);
		return instance;
	});
}
function dispatchRemoteRequest(name, ...request) {
	const provider = providers.get(name);
	if (!provider) throw new Error(`Remote class '${name}' is unavailable.`);
	const metadata = getProviderMetadata(provider.prototype);
	const { identifier, methods, properties, statics } = metadata;
	const [operation] = request;
	switch (operation) {
		case "refs": return {
			identifier: identifier ?? null,
			methods: [...methods],
			properties: [...properties],
			statics: {
				methods: [...statics.methods],
				properties: [...statics.properties]
			}
		};
		case "read": {
			const [, id] = request;
			const instance = resolveInstance(provider, metadata, name, id);
			return Object.fromEntries([...properties].map((property) => [property, Reflect.get(instance, property)]));
		}
		case "read_static": {
			const [, property] = request;
			if (!statics.properties.has(property)) throw new Error(`${name} does not expose static property '${property}'.`);
			return Reflect.get(provider, property);
		}
		case "invoke": {
			const [, id, method, ...args] = request;
			if (!methods.has(method)) throw new Error(`${name} does not expose '${method}'.`);
			const instance = resolveInstance(provider, metadata, name, id);
			return Reflect.apply(Reflect.get(instance, method), instance, args);
		}
		case "invoke_static": {
			const [, method, ...args] = request;
			if (!statics.methods.has(method)) throw new Error(`${name} does not expose static method '${method}'.`);
			return Reflect.apply(Reflect.get(provider, method), provider, args);
		}
		default: throw new Error(`Unknown remote operation '${operation}'.`);
	}
}
/** Base class for classes that use a remote provider. */
var RemoteClassConsumer = class {
	/** Returns a proxy for the remote instance with the given ID. */
	static fromId(id) {
		const key = normalizeId(id);
		const { name, resource, identifier, properties, instances } = bindConsumer(this);
		if (!identifier) throw new Error(`${name} does not expose instances.`);
		return internInstance(instances, key, () => {
			const snapshot = callRemote(resource, name, "read", key);
			if (!Object.hasOwn(snapshot, identifier) || normalizeId(snapshot[identifier]) !== key) throw new Error(`${name} returned a different identifier for '${key}'.`);
			const instance = Reflect.construct(this, []);
			for (const property of properties) Object.defineProperty(instance, property, {
				configurable: true,
				enumerable: true,
				writable: property !== identifier,
				value: Object.hasOwn(snapshot, property) ? snapshot[property] : void 0
			});
			return instance;
		});
	}
	/** Binds a consumer class to its configured provider. */
	static connect() {
		bindConsumer(this);
		return this;
	}
};
function bindConsumer(consumer) {
	const { name, prototype } = consumer;
	const resource = consumer.resource?.trim();
	if (!resource) throw new TypeError(`${name} requires a non-empty static resource.`);
	const existing = consumerBindings.get(prototype);
	if (existing) {
		if (name !== existing.name || resource !== existing.resource) throw new Error(`${name} is already bound to '${existing.resource}:${existing.name}'.`);
		return existing;
	}
	const { identifier, methods, properties, statics } = callRemote(resource, name, "refs");
	for (const member of [...methods, ...properties]) if (member in prototype) throw new Error(`${name} already defines '${member}'.`);
	for (const member of [...statics.methods, ...statics.properties]) if (member in consumer) throw new Error(`${name} already defines static member '${member}'.`);
	if (identifier !== null) for (const method of methods) Object.defineProperty(prototype, method, {
		configurable: true,
		writable: true,
		value(...args) {
			const id = normalizeId(Reflect.get(this, identifier));
			return callRemote(resource, name, "invoke", id, method, ...args);
		}
	});
	for (const method of statics.methods) Object.defineProperty(consumer, method, {
		configurable: true,
		writable: true,
		value: (...args) => callRemote(resource, name, "invoke_static", method, ...args)
	});
	for (const property of statics.properties) Object.defineProperty(consumer, property, {
		configurable: true,
		enumerable: true,
		get: () => callRemote(resource, name, "read_static", property)
	});
	const binding = {
		name,
		resource,
		identifier,
		properties,
		instances: /* @__PURE__ */ new Map()
	};
	consumerBindings.set(prototype, binding);
	return binding;
}
function callRemote(resource, name, ...request) {
	const resourceExports = globalThis.exports[resource];
	const callback = resourceExports?.[remoteExport];
	if (typeof callback !== "function") throw new Error(`Remote export '${resource}:${remoteExport}' is unavailable.`);
	return Reflect.apply(callback, resourceExports, [name, ...request]);
}
// node_modules/.store/lru.min@1.1.5/node_modules/lru.min/lib/index.mjs
const createLRU = (options) => {
	let { max } = options;
	if (!(Number.isInteger(max) && max > 0)) throw new TypeError("`max` must be a positive integer");
	let size = 0;
	let head = 0;
	let tail = 0;
	let free = [];
	const { onEviction } = options;
	const keyMap = /* @__PURE__ */ new Map();
	const keyList = new Array(max).fill(void 0);
	const valList = new Array(max).fill(void 0);
	const next = new Array(max).fill(0);
	const prev = new Array(max).fill(0);
	const linkTail = (index) => {
		next[tail] = index;
		prev[index] = tail;
		next[index] = 0;
		tail = index;
	};
	const moveToTail = (index) => {
		if (index === tail) return;
		const nextIndex = next[index];
		const prevIndex = prev[index];
		if (index === head) head = nextIndex;
		else next[prevIndex] = nextIndex;
		prev[nextIndex] = prevIndex;
		linkTail(index);
	};
	const _shrink = (newMax) => {
		let current = tail;
		const preserve = Math.min(size, newMax);
		const remove = size - preserve;
		const newKeyList = new Array(preserve);
		const newValList = new Array(preserve);
		for (let i = 0; i < remove; i++) {
			const key = keyList[head];
			onEviction?.(key, valList[head]);
			keyMap.delete(key);
			head = next[head];
		}
		for (let i = preserve - 1; i >= 0; i--) {
			newKeyList[i] = keyList[current];
			newValList[i] = valList[current];
			keyMap.set(keyList[current], i);
			current = prev[current];
		}
		head = 0;
		tail = preserve - 1;
		size = preserve;
		keyList.length = newMax;
		valList.length = newMax;
		next.length = newMax;
		prev.length = newMax;
		for (let i = 0; i < preserve; i++) {
			keyList[i] = newKeyList[i];
			valList[i] = newValList[i];
			next[i] = i + 1;
			prev[i] = i - 1;
		}
		free = [];
		for (let i = preserve; i < newMax; i++) {
			keyList[i] = void 0;
			valList[i] = void 0;
			free.push(i);
		}
	};
	const _grow = (newMax) => {
		keyList.length = newMax;
		valList.length = newMax;
		next.length = newMax;
		prev.length = newMax;
		keyList.fill(void 0, max);
		valList.fill(void 0, max);
		next.fill(0, max);
		prev.fill(0, max);
	};
	return {
		/** Adds a key-value pair to the cache. Updates the value if the key already exists. */
		set(key, value) {
			if (key === void 0) return;
			let index = keyMap.get(key);
			if (index === void 0) {
				if (size === max) {
					index = head;
					const evictKey = keyList[index];
					onEviction?.(evictKey, valList[index]);
					keyMap.delete(evictKey);
					head = next[index];
					prev[head] = 0;
				} else {
					index = free.length > 0 ? free.pop() : size;
					size++;
				}
				keyMap.set(key, index);
				keyList[index] = key;
				valList[index] = value;
				if (size === 1) head = tail = index;
				else linkTail(index);
			} else {
				onEviction?.(key, valList[index]);
				valList[index] = value;
				moveToTail(index);
			}
		},
		/** Retrieves the value for a given key and moves the key to the most recent position. */
		get(key) {
			const index = keyMap.get(key);
			if (index === void 0) return;
			if (index !== tail) moveToTail(index);
			return valList[index];
		},
		/** Retrieves the value for a given key without changing its position. */
		peek: (key) => {
			const index = keyMap.get(key);
			return index !== void 0 ? valList[index] : void 0;
		},
		/** Checks if a key exists in the cache. */
		has: (key) => keyMap.has(key),
		/** Iterates over all keys in the cache, from most recent to least recent. */
		*keys() {
			let current = tail;
			for (let i = 0; i < size; i++) {
				yield keyList[current];
				current = prev[current];
			}
		},
		/** Iterates over all values in the cache, from most recent to least recent. */
		*values() {
			let current = tail;
			for (let i = 0; i < size; i++) {
				yield valList[current];
				current = prev[current];
			}
		},
		/** Iterates over `[key, value]` pairs in the cache, from most recent to least recent. */
		*entries() {
			let current = tail;
			for (let i = 0; i < size; i++) {
				yield [keyList[current], valList[current]];
				current = prev[current];
			}
		},
		/** Iterates over each value-key pair in the cache, from most recent to least recent. */
		forEach: (callback) => {
			let current = tail;
			for (let i = 0; i < size; i++) {
				const key = keyList[current];
				const value = valList[current];
				callback(value, key);
				current = prev[current];
			}
		},
		/** Deletes a key-value pair from the cache. */
		delete(key) {
			const index = keyMap.get(key);
			if (index === void 0) return false;
			onEviction?.(key, valList[index]);
			keyMap.delete(key);
			free.push(index);
			keyList[index] = void 0;
			valList[index] = void 0;
			const prevIndex = prev[index];
			const nextIndex = next[index];
			if (index === head) head = nextIndex;
			else next[prevIndex] = nextIndex;
			if (index === tail) tail = prevIndex;
			else prev[nextIndex] = prevIndex;
			size--;
			return true;
		},
		/** Evicts the oldest item or the specified number of the oldest items from the cache. */
		evict: (number) => {
			let toPrune = Math.min(number, size);
			while (toPrune > 0) {
				const evictHead = head;
				const key = keyList[evictHead];
				onEviction?.(key, valList[evictHead]);
				keyMap.delete(key);
				keyList[evictHead] = void 0;
				valList[evictHead] = void 0;
				head = next[evictHead];
				prev[head] = 0;
				size--;
				free.push(evictHead);
				toPrune--;
			}
			if (size === 0) head = tail = 0;
		},
		/** Clears all key-value pairs from the cache. */
		clear() {
			if (onEviction) {
				let current = head;
				for (let i = 0; i < size; i++) {
					onEviction(keyList[current], valList[current]);
					current = next[current];
				}
			}
			keyMap.clear();
			keyList.fill(void 0);
			valList.fill(void 0);
			free = [];
			size = 0;
			head = tail = 0;
		},
		/** Resizes the cache to a new maximum size, evicting items if necessary. */
		resize: (newMax) => {
			if (!(Number.isInteger(newMax) && newMax > 0)) throw new TypeError("`max` must be a positive integer");
			if (newMax === max) return;
			if (newMax < max) _shrink(newMax);
			else _grow(newMax);
			max = newMax;
		},
		/** Returns the maximum number of items that can be stored in the cache. */
		get max() {
			return max;
		},
		/** Returns the number of items currently stored in the cache. */
		get size() {
			return size;
		},
		/** Returns the number of currently available slots in the cache before reaching the maximum size. */
		get available() {
			return max - size;
		}
	};
};
// src/database/server/sqlite.ts
function encode(value) {
	return JSON.stringify(value);
}
function decode(value) {
	return JSON.parse(value);
}
function uuidToBuffer(uuid) {
	if (typeof uuid !== "string") throw new TypeError(`UUID must be a string.`);
	return Buffer.from(uuid.replaceAll("-", ""), "hex");
}
function uuidFromBuffer(arr) {
	if (!(arr instanceof Uint8Array) || arr.byteLength !== 16) throw new TypeError("UUID must be a 16-byte Uint8Array");
	const hex = Buffer.from(arr).toString("hex");
	return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}
var Connection = class {
	cache = createLRU({ max: 100 });
	connection;
	constructor(readOnly = false) {
		this.connection = new DatabaseSync("ox.db", { readOnly });
		if (readOnly) this.connection.exec(`
        PRAGMA mmap_size = 134217728;
        PRAGMA cache_size = -8192;
        PRAGMA foreign_keys = ON;
      `);
		else this.connection.exec(`
        PRAGMA journal_mode = WAL;
        PRAGMA synchronous = NORMAL;
        PRAGMA journal_size_limit = 16777216;
        PRAGMA mmap_size = 134217728;
        PRAGMA cache_size = -8192;
        PRAGMA foreign_keys = ON;
      `);
		this.connection.function("uuid_to_blob", { deterministic: true }, uuidToBuffer);
		this.connection.function("uuid_from_blob", { deterministic: true }, uuidFromBuffer);
	}
	prepare(query) {
		const sql = typeof query === "string" ? query : query.join("?");
		let statement = this.cache.get(sql);
		if (statement) return statement;
		statement = this.connection.prepare(sql);
		this.cache.set(sql, statement);
		return statement;
	}
	run(query, ...values) {
		return this.prepare(query).run(...values);
	}
	get(query, ...values) {
		return this.prepare(query).get(...values);
	}
	all(query, ...values) {
		return this.prepare(query).all(...values);
	}
	exec(sql) {
		this.connection.exec(sql);
	}
};
const db = new Connection();
const readdb = new Connection(true);
db.exec(LoadResourceFile(cache.resource, "resource/db.sql"));
cfxExport("dbFindOne", (query, parameters = []) => readdb.get(query, ...parameters));
cfxExport("dbFindAll", (query, parameters = []) => readdb.all(query, ...parameters));
// src/anticheese/server/advisories.ts
const convars = [
	{
		name: "sv_stateBagStrictMode",
		recommended: true,
		default: false
	},
	{
		name: "sv_enableNetworkedSounds",
		recommended: false,
		default: false
	},
	{
		name: "sv_enableNetworkedPhoneExplosions",
		recommended: false,
		default: false
	},
	{
		name: "sv_protectServerEntities",
		recommended: true,
		default: false
	},
	{
		name: "sv_enableNetworkedScriptEntityStates",
		recommended: false,
		default: true
	},
	{
		name: "sv_filterRequestControl",
		recommended: 2,
		default: 0
	},
	{
		name: "sv_scriptHookAllowed",
		recommended: false,
		default: false
	}
];
setTimeout(() => {
	const ignoreAdvisories = new Set(JSON.parse(GetConvar("ox:ignoreSecurityAdvisory", "[]")));
	const settings = [];
	for (const { name, recommended, default: defaultValue } of convars) {
		if (ignoreAdvisories.has(`sv_${name}`)) continue;
		const value = JSON.parse(GetConvar(name, String(defaultValue)));
		if (value === recommended || typeof recommended === "number" && value >= recommended) continue;
		const key = typeof recommended === "number" ? "security.recommended_minimum" : "security.recommended_value";
		settings.push(Locale(key, name, String(value), recommended));
	}
	if (!settings.length) return;
	console.warn(Locale("security.unsafe_convars", settings.length, settings.join("\n")));
}, 2e3);
// src/anticheese/server/game-events/rate-limit.ts
function createEventRateLimiter({ perSecond, burst }) {
	const buckets = /* @__PURE__ */ new Map();
	on("playerDropped", () => buckets.delete(source));
	return (playerId) => {
		const now = Date.now();
		const bucket = buckets.get(playerId) ?? {
			tokens: burst,
			updatedAt: now
		};
		const updatedAt = Math.max(now, bucket.updatedAt);
		const elapsedSeconds = (updatedAt - bucket.updatedAt) / 1e3;
		bucket.tokens = Math.min(burst, bucket.tokens + elapsedSeconds * perSecond);
		bucket.updatedAt = updatedAt;
		buckets.set(playerId, bucket);
		if (bucket.tokens < 1) return false;
		bucket.tokens -= 1;
		return true;
	};
}
function onGameEvent(eventName, limit, handler) {
	const allow = createEventRateLimiter(limit);
	on(eventName, (sender, payload) => {
		const playerId = +sender;
		if (!allow(playerId)) return CancelEvent();
		handler?.(playerId, payload);
	});
}
// src/anticheese/server/game-events/index.ts
onGameEvent("respawnPlayerPedEvent", {
	perSecond: 2,
	burst: 4
});
onGameEvent("ptFxEvent", {
	perSecond: 30,
	burst: 60
});
onGameEvent("explosionEvent", {
	perSecond: 10,
	burst: 20
});
onGameEvent("fireEvent", {
	perSecond: 10,
	burst: 20
});
// src/anticheese/server/states.ts
/**
* Removes players from the server if server-set only states are modified by the client.
*
* For servers not using `sv_stateBagStrictMode true`.
*/
function secureState(bag, key, value, reserved, replicated) {
	if (!replicated) return;
	const playerId = bag.startsWith("player:") ? GetPlayerFromStateBagName(bag) : NetworkGetEntityOwner(GetEntityFromStateBagName(bag));
	if (!playerId) return;
	if (reserved) {
		console.warn(Locale("security.invalid_state_log", playerId, bag, key, String(value)));
		DropPlayer(playerId, Locale("security.invalid_state"));
	}
}
AddStateBagChangeHandler("ox_uuid", "", secureState);
AddStateBagChangeHandler("ox_user_id", "", secureState);
AddStateBagChangeHandler("ox_char_id", "", secureState);
// node_modules/.store/semver@7.8.6/node_modules/semver/internal/constants.js
var require_constants = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = {
		MAX_LENGTH: 256,
		MAX_SAFE_COMPONENT_LENGTH: 16,
		MAX_SAFE_BUILD_LENGTH: 250,
		MAX_SAFE_INTEGER: Number.MAX_SAFE_INTEGER || 
		/* istanbul ignore next */ 9007199254740991,
		WHITESPACE_CHARACTERS: [
			"	",
			"\n",
			"\v",
			"\f",
			"\r",
			" ",
			"\xA0",
			" ",
			" ",
			" ",
			" ",
			" ",
			" ",
			" ",
			" ",
			" ",
			" ",
			" ",
			" ",
			"\u2028",
			"\u2029",
			" ",
			" ",
			"　",
			"﻿"
		],
		RELEASE_TYPES: [
			"major",
			"premajor",
			"minor",
			"preminor",
			"patch",
			"prepatch",
			"prerelease"
		],
		SEMVER_SPEC_VERSION: "2.0.0",
		FLAG_INCLUDE_PRERELEASE: 1,
		FLAG_LOOSE: 2
	};
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/internal/debug.js
var require_debug = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = typeof process === "object" && process.env && process.env.NODE_DEBUG && /\bsemver\b/i.test(process.env.NODE_DEBUG) ? (...args) => console.error("SEMVER", ...args) : () => {};
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/internal/re.js
var require_re = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const { MAX_SAFE_COMPONENT_LENGTH, MAX_SAFE_BUILD_LENGTH, MAX_LENGTH } = require_constants();
	const debug = require_debug();
	exports = module.exports = {};
	const re = exports.re = [];
	const safeRe = exports.safeRe = [];
	const src = exports.src = [];
	const safeSrc = exports.safeSrc = [];
	const t = exports.t = {};
	let R = 0;
	const LETTERDASHNUMBER = "[a-zA-Z0-9-]";
	const safeRegexReplacements = [
		["\\s", 1],
		["\\d", MAX_LENGTH],
		[LETTERDASHNUMBER, MAX_SAFE_BUILD_LENGTH]
	];
	const makeSafeRegex = (value) => {
		for (const [token, max] of safeRegexReplacements) value = value.split(`${token}*`).join(`${token}{0,${max}}`).split(`${token}+`).join(`${token}{1,${max}}`);
		return value;
	};
	const createToken = (name, value, isGlobal) => {
		const safe = makeSafeRegex(value);
		const index = R++;
		debug(name, index, value);
		t[name] = index;
		src[index] = value;
		safeSrc[index] = safe;
		re[index] = new RegExp(value, isGlobal ? "g" : void 0);
		safeRe[index] = new RegExp(safe, isGlobal ? "g" : void 0);
	};
	createToken("NUMERICIDENTIFIER", "0|[1-9]\\d*");
	createToken("NUMERICIDENTIFIERLOOSE", "\\d+");
	createToken("NONNUMERICIDENTIFIER", `\\d*[a-zA-Z-]${LETTERDASHNUMBER}*`);
	createToken("MAINVERSION", `(${src[t.NUMERICIDENTIFIER]})\\.(${src[t.NUMERICIDENTIFIER]})\\.(${src[t.NUMERICIDENTIFIER]})`);
	createToken("MAINVERSIONLOOSE", `(${src[t.NUMERICIDENTIFIERLOOSE]})\\.(${src[t.NUMERICIDENTIFIERLOOSE]})\\.(${src[t.NUMERICIDENTIFIERLOOSE]})`);
	createToken("PRERELEASEIDENTIFIER", `(?:${src[t.NONNUMERICIDENTIFIER]}|${src[t.NUMERICIDENTIFIER]})`);
	createToken("PRERELEASEIDENTIFIERLOOSE", `(?:${src[t.NONNUMERICIDENTIFIER]}|${src[t.NUMERICIDENTIFIERLOOSE]})`);
	createToken("PRERELEASE", `(?:-(${src[t.PRERELEASEIDENTIFIER]}(?:\\.${src[t.PRERELEASEIDENTIFIER]})*))`);
	createToken("PRERELEASELOOSE", `(?:-?(${src[t.PRERELEASEIDENTIFIERLOOSE]}(?:\\.${src[t.PRERELEASEIDENTIFIERLOOSE]})*))`);
	createToken("BUILDIDENTIFIER", `${LETTERDASHNUMBER}+`);
	createToken("BUILD", `(?:\\+(${src[t.BUILDIDENTIFIER]}(?:\\.${src[t.BUILDIDENTIFIER]})*))`);
	createToken("FULLPLAIN", `v?${src[t.MAINVERSION]}${src[t.PRERELEASE]}?${src[t.BUILD]}?`);
	createToken("FULL", `^${src[t.FULLPLAIN]}$`);
	createToken("LOOSEPLAIN", `[v=\\s]*${src[t.MAINVERSIONLOOSE]}${src[t.PRERELEASELOOSE]}?${src[t.BUILD]}?`);
	createToken("LOOSE", `^${src[t.LOOSEPLAIN]}$`);
	createToken("GTLT", "((?:<|>)?=?)");
	createToken("XRANGEIDENTIFIERLOOSE", `${src[t.NUMERICIDENTIFIERLOOSE]}|x|X|\\*`);
	createToken("XRANGEIDENTIFIER", `${src[t.NUMERICIDENTIFIER]}|x|X|\\*`);
	createToken("XRANGEPLAIN", `[v=\\s]*(${src[t.XRANGEIDENTIFIER]})(?:\\.(${src[t.XRANGEIDENTIFIER]})(?:\\.(${src[t.XRANGEIDENTIFIER]})(?:${src[t.PRERELEASE]})?${src[t.BUILD]}?)?)?`);
	createToken("XRANGEPLAINLOOSE", `[v=\\s]*(${src[t.XRANGEIDENTIFIERLOOSE]})(?:\\.(${src[t.XRANGEIDENTIFIERLOOSE]})(?:\\.(${src[t.XRANGEIDENTIFIERLOOSE]})(?:${src[t.PRERELEASELOOSE]})?${src[t.BUILD]}?)?)?`);
	createToken("XRANGE", `^${src[t.GTLT]}\\s*${src[t.XRANGEPLAIN]}$`);
	createToken("XRANGELOOSE", `^${src[t.GTLT]}\\s*${src[t.XRANGEPLAINLOOSE]}$`);
	createToken("COERCEPLAIN", `(^|[^\\d])(\\d{1,${MAX_SAFE_COMPONENT_LENGTH}})(?:\\.(\\d{1,${MAX_SAFE_COMPONENT_LENGTH}}))?(?:\\.(\\d{1,${MAX_SAFE_COMPONENT_LENGTH}}))?`);
	createToken("COERCE", `${src[t.COERCEPLAIN]}(?:$|[^\\d])`);
	createToken("COERCEFULL", src[t.COERCEPLAIN] + `(?:${src[t.PRERELEASE]})?(?:${src[t.BUILD]})?(?:$|[^\\d])`);
	createToken("COERCERTL", src[t.COERCE], true);
	createToken("COERCERTLFULL", src[t.COERCEFULL], true);
	createToken("LONETILDE", "(?:~>?)");
	createToken("TILDETRIM", `(\\s*)${src[t.LONETILDE]}\\s+`, true);
	exports.tildeTrimReplace = "$1~";
	createToken("TILDE", `^${src[t.LONETILDE]}${src[t.XRANGEPLAIN]}$`);
	createToken("TILDELOOSE", `^${src[t.LONETILDE]}${src[t.XRANGEPLAINLOOSE]}$`);
	createToken("LONECARET", "(?:\\^)");
	createToken("CARETTRIM", `(\\s*)${src[t.LONECARET]}\\s+`, true);
	exports.caretTrimReplace = "$1^";
	createToken("CARET", `^${src[t.LONECARET]}${src[t.XRANGEPLAIN]}$`);
	createToken("CARETLOOSE", `^${src[t.LONECARET]}${src[t.XRANGEPLAINLOOSE]}$`);
	createToken("COMPARATORLOOSE", `^${src[t.GTLT]}\\s*(${src[t.LOOSEPLAIN]})$|^$`);
	createToken("COMPARATOR", `^${src[t.GTLT]}\\s*(${src[t.FULLPLAIN]})$|^$`);
	createToken("COMPARATORTRIM", `(\\s*)${src[t.GTLT]}\\s*(${src[t.LOOSEPLAIN]}|${src[t.XRANGEPLAIN]})`, true);
	exports.comparatorTrimReplace = "$1$2$3";
	createToken("HYPHENRANGE", `^\\s*(${src[t.XRANGEPLAIN]})\\s+-\\s+(${src[t.XRANGEPLAIN]})\\s*$`);
	createToken("HYPHENRANGELOOSE", `^\\s*(${src[t.XRANGEPLAINLOOSE]})\\s+-\\s+(${src[t.XRANGEPLAINLOOSE]})\\s*$`);
	createToken("STAR", "(<|>)?=?\\s*\\*");
	createToken("GTE0", "^\\s*>=\\s*0\\.0\\.0\\s*$");
	createToken("GTE0PRE", "^\\s*>=\\s*0\\.0\\.0-0\\s*$");
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/internal/parse-options.js
var require_parse_options = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const looseOption = Object.freeze({ loose: true });
	const emptyOpts = Object.freeze({});
	const parseOptions = (options) => {
		if (!options) return emptyOpts;
		if (typeof options !== "object") return looseOption;
		return options;
	};
	module.exports = parseOptions;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/internal/identifiers.js
var require_identifiers = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const numeric = /^[0-9]+$/;
	const compareIdentifiers = (a, b) => {
		if (typeof a === "number" && typeof b === "number") return a === b ? 0 : a < b ? -1 : 1;
		const anum = numeric.test(a);
		const bnum = numeric.test(b);
		if (anum && bnum) {
			a = +a;
			b = +b;
		}
		return a === b ? 0 : anum && !bnum ? -1 : bnum && !anum ? 1 : a < b ? -1 : 1;
	};
	const rcompareIdentifiers = (a, b) => compareIdentifiers(b, a);
	module.exports = {
		compareIdentifiers,
		rcompareIdentifiers
	};
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/classes/semver.js
var require_semver$1 = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const debug = require_debug();
	const { MAX_LENGTH, MAX_SAFE_INTEGER } = require_constants();
	const { safeRe: re, t } = require_re();
	const parseOptions = require_parse_options();
	const { compareIdentifiers } = require_identifiers();
	const isPrereleaseIdentifier = (prerelease, identifier) => {
		const identifiers = identifier.split(".");
		if (identifiers.length > prerelease.length) return false;
		for (let i = 0; i < identifiers.length; i++) if (compareIdentifiers(prerelease[i], identifiers[i]) !== 0) return false;
		return true;
	};
	module.exports = class SemVer {
		constructor(version, options) {
			options = parseOptions(options);
			if (version instanceof SemVer) {
				if (version.loose === !!options.loose && version.includePrerelease === !!options.includePrerelease) return version;
				else version = version.version;
			} else if (typeof version !== "string") throw new TypeError(`Invalid version. Must be a string. Got type "${typeof version}".`);
			if (version.length > MAX_LENGTH) throw new TypeError(`version is longer than ${MAX_LENGTH} characters`);
			debug("SemVer", version, options);
			this.options = options;
			this.loose = !!options.loose;
			this.includePrerelease = !!options.includePrerelease;
			const m = version.trim().match(options.loose ? re[t.LOOSE] : re[t.FULL]);
			if (!m) throw new TypeError(`Invalid Version: ${version}`);
			this.raw = version;
			this.major = +m[1];
			this.minor = +m[2];
			this.patch = +m[3];
			if (this.major > MAX_SAFE_INTEGER || this.major < 0) throw new TypeError("Invalid major version");
			if (this.minor > MAX_SAFE_INTEGER || this.minor < 0) throw new TypeError("Invalid minor version");
			if (this.patch > MAX_SAFE_INTEGER || this.patch < 0) throw new TypeError("Invalid patch version");
			if (!m[4]) this.prerelease = [];
			else this.prerelease = m[4].split(".").map((id) => {
				if (/^[0-9]+$/.test(id)) {
					const num = +id;
					if (num >= 0 && num < MAX_SAFE_INTEGER) return num;
				}
				return id;
			});
			this.build = m[5] ? m[5].split(".") : [];
			this.format();
		}
		format() {
			this.version = `${this.major}.${this.minor}.${this.patch}`;
			if (this.prerelease.length) this.version += `-${this.prerelease.join(".")}`;
			return this.version;
		}
		toString() {
			return this.version;
		}
		compare(other) {
			debug("SemVer.compare", this.version, this.options, other);
			if (!(other instanceof SemVer)) {
				if (typeof other === "string" && other === this.version) return 0;
				other = new SemVer(other, this.options);
			}
			if (other.version === this.version) return 0;
			return this.compareMain(other) || this.comparePre(other);
		}
		compareMain(other) {
			if (!(other instanceof SemVer)) other = new SemVer(other, this.options);
			if (this.major < other.major) return -1;
			if (this.major > other.major) return 1;
			if (this.minor < other.minor) return -1;
			if (this.minor > other.minor) return 1;
			if (this.patch < other.patch) return -1;
			if (this.patch > other.patch) return 1;
			return 0;
		}
		comparePre(other) {
			if (!(other instanceof SemVer)) other = new SemVer(other, this.options);
			if (this.prerelease.length && !other.prerelease.length) return -1;
			else if (!this.prerelease.length && other.prerelease.length) return 1;
			else if (!this.prerelease.length && !other.prerelease.length) return 0;
			let i = 0;
			do {
				const a = this.prerelease[i];
				const b = other.prerelease[i];
				debug("prerelease compare", i, a, b);
				if (a === void 0 && b === void 0) return 0;
				else if (b === void 0) return 1;
				else if (a === void 0) return -1;
				else if (a === b) continue;
				else return compareIdentifiers(a, b);
			} while (++i);
		}
		compareBuild(other) {
			if (!(other instanceof SemVer)) other = new SemVer(other, this.options);
			let i = 0;
			do {
				const a = this.build[i];
				const b = other.build[i];
				debug("build compare", i, a, b);
				if (a === void 0 && b === void 0) return 0;
				else if (b === void 0) return 1;
				else if (a === void 0) return -1;
				else if (a === b) continue;
				else return compareIdentifiers(a, b);
			} while (++i);
		}
		inc(release, identifier, identifierBase) {
			if (release.startsWith("pre")) {
				if (!identifier && identifierBase === false) throw new Error("invalid increment argument: identifier is empty");
				if (identifier) {
					const match = `-${identifier}`.match(this.options.loose ? re[t.PRERELEASELOOSE] : re[t.PRERELEASE]);
					if (!match || match[1] !== identifier) throw new Error(`invalid identifier: ${identifier}`);
				}
			}
			switch (release) {
				case "premajor":
					this.prerelease.length = 0;
					this.patch = 0;
					this.minor = 0;
					this.major++;
					this.inc("pre", identifier, identifierBase);
					break;
				case "preminor":
					this.prerelease.length = 0;
					this.patch = 0;
					this.minor++;
					this.inc("pre", identifier, identifierBase);
					break;
				case "prepatch":
					this.prerelease.length = 0;
					this.inc("patch", identifier, identifierBase);
					this.inc("pre", identifier, identifierBase);
					break;
				case "prerelease":
					if (this.prerelease.length === 0) this.inc("patch", identifier, identifierBase);
					this.inc("pre", identifier, identifierBase);
					break;
				case "release":
					if (this.prerelease.length === 0) throw new Error(`version ${this.raw} is not a prerelease`);
					this.prerelease.length = 0;
					break;
				case "major":
					if (this.minor !== 0 || this.patch !== 0 || this.prerelease.length === 0) this.major++;
					this.minor = 0;
					this.patch = 0;
					this.prerelease = [];
					break;
				case "minor":
					if (this.patch !== 0 || this.prerelease.length === 0) this.minor++;
					this.patch = 0;
					this.prerelease = [];
					break;
				case "patch":
					if (this.prerelease.length === 0) this.patch++;
					this.prerelease = [];
					break;
				case "pre": {
					const base = Number(identifierBase) ? 1 : 0;
					if (this.prerelease.length === 0) this.prerelease = [base];
					else {
						let i = this.prerelease.length;
						while (--i >= 0) if (typeof this.prerelease[i] === "number") {
							this.prerelease[i]++;
							i = -2;
						}
						if (i === -1) {
							if (identifier === this.prerelease.join(".") && identifierBase === false) throw new Error("invalid increment argument: identifier already exists");
							this.prerelease.push(base);
						}
					}
					if (identifier) {
						let prerelease = [identifier, base];
						if (identifierBase === false) prerelease = [identifier];
						if (isPrereleaseIdentifier(this.prerelease, identifier)) {
							const prereleaseBase = this.prerelease[identifier.split(".").length];
							if (isNaN(prereleaseBase)) this.prerelease = prerelease;
						} else this.prerelease = prerelease;
					}
					break;
				}
				default: throw new Error(`invalid increment argument: ${release}`);
			}
			this.raw = this.format();
			if (this.build.length) this.raw += `+${this.build.join(".")}`;
			return this;
		}
	};
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/parse.js
var require_parse = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const SemVer = require_semver$1();
	const parse = (version, options, throwErrors = false) => {
		if (version instanceof SemVer) return version;
		try {
			return new SemVer(version, options);
		} catch (er) {
			if (!throwErrors) return null;
			throw er;
		}
	};
	module.exports = parse;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/valid.js
var require_valid$1 = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const parse = require_parse();
	const valid = (version, options) => {
		const v = parse(version, options);
		return v ? v.version : null;
	};
	module.exports = valid;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/clean.js
var require_clean = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const parse = require_parse();
	const clean = (version, options) => {
		const s = parse(version.trim().replace(/^[=v]+/, ""), options);
		return s ? s.version : null;
	};
	module.exports = clean;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/inc.js
var require_inc = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const SemVer = require_semver$1();
	const inc = (version, release, options, identifier, identifierBase) => {
		if (typeof options === "string") {
			identifierBase = identifier;
			identifier = options;
			options = void 0;
		}
		try {
			return new SemVer(version instanceof SemVer ? version.version : version, options).inc(release, identifier, identifierBase).version;
		} catch (er) {
			return null;
		}
	};
	module.exports = inc;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/diff.js
var require_diff = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const parse = require_parse();
	const diff = (version1, version2) => {
		const v1 = parse(version1, null, true);
		const v2 = parse(version2, null, true);
		const comparison = v1.compare(v2);
		if (comparison === 0) return null;
		const v1Higher = comparison > 0;
		const highVersion = v1Higher ? v1 : v2;
		const lowVersion = v1Higher ? v2 : v1;
		const highHasPre = !!highVersion.prerelease.length;
		if (!!lowVersion.prerelease.length && !highHasPre) {
			if (!lowVersion.patch && !lowVersion.minor) return "major";
			if (lowVersion.compareMain(highVersion) === 0) {
				if (lowVersion.minor && !lowVersion.patch) return "minor";
				return "patch";
			}
		}
		const prefix = highHasPre ? "pre" : "";
		if (v1.major !== v2.major) return prefix + "major";
		if (v1.minor !== v2.minor) return prefix + "minor";
		if (v1.patch !== v2.patch) return prefix + "patch";
		return "prerelease";
	};
	module.exports = diff;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/major.js
var require_major = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const SemVer = require_semver$1();
	const major = (a, loose) => new SemVer(a, loose).major;
	module.exports = major;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/minor.js
var require_minor = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const SemVer = require_semver$1();
	const minor = (a, loose) => new SemVer(a, loose).minor;
	module.exports = minor;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/patch.js
var require_patch = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const SemVer = require_semver$1();
	const patch = (a, loose) => new SemVer(a, loose).patch;
	module.exports = patch;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/prerelease.js
var require_prerelease = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const parse = require_parse();
	const prerelease = (version, options) => {
		const parsed = parse(version, options);
		return parsed && parsed.prerelease.length ? parsed.prerelease : null;
	};
	module.exports = prerelease;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/compare.js
var require_compare = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const SemVer = require_semver$1();
	const compare = (a, b, loose) => new SemVer(a, loose).compare(new SemVer(b, loose));
	module.exports = compare;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/rcompare.js
var require_rcompare = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const compare = require_compare();
	const rcompare = (a, b, loose) => compare(b, a, loose);
	module.exports = rcompare;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/compare-loose.js
var require_compare_loose = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const compare = require_compare();
	const compareLoose = (a, b) => compare(a, b, true);
	module.exports = compareLoose;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/compare-build.js
var require_compare_build = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const SemVer = require_semver$1();
	const compareBuild = (a, b, loose) => {
		const versionA = new SemVer(a, loose);
		const versionB = new SemVer(b, loose);
		return versionA.compare(versionB) || versionA.compareBuild(versionB);
	};
	module.exports = compareBuild;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/sort.js
var require_sort = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const compareBuild = require_compare_build();
	const sort = (list, loose) => list.sort((a, b) => compareBuild(a, b, loose));
	module.exports = sort;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/rsort.js
var require_rsort = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const compareBuild = require_compare_build();
	const rsort = (list, loose) => list.sort((a, b) => compareBuild(b, a, loose));
	module.exports = rsort;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/gt.js
var require_gt = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const compare = require_compare();
	const gt = (a, b, loose) => compare(a, b, loose) > 0;
	module.exports = gt;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/lt.js
var require_lt = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const compare = require_compare();
	const lt = (a, b, loose) => compare(a, b, loose) < 0;
	module.exports = lt;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/eq.js
var require_eq = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const compare = require_compare();
	const eq = (a, b, loose) => compare(a, b, loose) === 0;
	module.exports = eq;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/neq.js
var require_neq = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const compare = require_compare();
	const neq = (a, b, loose) => compare(a, b, loose) !== 0;
	module.exports = neq;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/gte.js
var require_gte = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const compare = require_compare();
	const gte = (a, b, loose) => compare(a, b, loose) >= 0;
	module.exports = gte;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/lte.js
var require_lte = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const compare = require_compare();
	const lte = (a, b, loose) => compare(a, b, loose) <= 0;
	module.exports = lte;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/cmp.js
var require_cmp = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const eq = require_eq();
	const neq = require_neq();
	const gt = require_gt();
	const gte = require_gte();
	const lt = require_lt();
	const lte = require_lte();
	const cmp = (a, op, b, loose) => {
		switch (op) {
			case "===":
				if (typeof a === "object") a = a.version;
				if (typeof b === "object") b = b.version;
				return a === b;
			case "!==":
				if (typeof a === "object") a = a.version;
				if (typeof b === "object") b = b.version;
				return a !== b;
			case "":
			case "=":
			case "==": return eq(a, b, loose);
			case "!=": return neq(a, b, loose);
			case ">": return gt(a, b, loose);
			case ">=": return gte(a, b, loose);
			case "<": return lt(a, b, loose);
			case "<=": return lte(a, b, loose);
			default: throw new TypeError(`Invalid operator: ${op}`);
		}
	};
	module.exports = cmp;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/coerce.js
var require_coerce = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const SemVer = require_semver$1();
	const parse = require_parse();
	const { safeRe: re, t } = require_re();
	const coerce = (version, options) => {
		if (version instanceof SemVer) return version;
		if (typeof version === "number") version = String(version);
		if (typeof version !== "string") return null;
		options = options || {};
		let match = null;
		if (!options.rtl) match = version.match(options.includePrerelease ? re[t.COERCEFULL] : re[t.COERCE]);
		else {
			const coerceRtlRegex = options.includePrerelease ? re[t.COERCERTLFULL] : re[t.COERCERTL];
			let next;
			while ((next = coerceRtlRegex.exec(version)) && (!match || match.index + match[0].length !== version.length)) {
				if (!match || next.index + next[0].length !== match.index + match[0].length) match = next;
				coerceRtlRegex.lastIndex = next.index + next[1].length + next[2].length;
			}
			coerceRtlRegex.lastIndex = -1;
		}
		if (match === null) return null;
		const major = match[2];
		const minor = match[3] || "0";
		const patch = match[4] || "0";
		const prerelease = options.includePrerelease && match[5] ? `-${match[5]}` : "";
		const build = options.includePrerelease && match[6] ? `+${match[6]}` : "";
		return parse(`${major}.${minor}.${patch}${prerelease}${build}`, options);
	};
	module.exports = coerce;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/truncate.js
var require_truncate = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const parse = require_parse();
	const constants = require_constants();
	const SemVer = require_semver$1();
	const truncate = (version, truncation, options) => {
		if (!constants.RELEASE_TYPES.includes(truncation)) return null;
		const clonedVersion = cloneInputVersion(version, options);
		return clonedVersion && doTruncation(clonedVersion, truncation);
	};
	const cloneInputVersion = (version, options) => {
		const versionStringToParse = version instanceof SemVer ? version.version : version;
		return parse(versionStringToParse, options);
	};
	const doTruncation = (version, truncation) => {
		if (isPrerelease(truncation)) return version.version;
		version.prerelease = [];
		switch (truncation) {
			case "major":
				version.minor = 0;
				version.patch = 0;
				break;
			case "minor": version.patch = 0;
		}
		return version.format();
	};
	const isPrerelease = (type) => {
		return type.startsWith("pre");
	};
	module.exports = truncate;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/internal/lrucache.js
var require_lrucache = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var LRUCache = class {
		constructor() {
			this.max = 1e3;
			this.map = /* @__PURE__ */ new Map();
		}
		get(key) {
			const value = this.map.get(key);
			if (value === void 0) return;
			else {
				this.map.delete(key);
				this.map.set(key, value);
				return value;
			}
		}
		delete(key) {
			return this.map.delete(key);
		}
		set(key, value) {
			if (!this.delete(key) && value !== void 0) {
				if (this.map.size >= this.max) {
					const firstKey = this.map.keys().next().value;
					this.delete(firstKey);
				}
				this.map.set(key, value);
			}
			return this;
		}
	};
	module.exports = LRUCache;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/internal/trim-comparator-whitespace.js
var require_trim_comparator_whitespace = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const { MAX_LENGTH, MAX_SAFE_BUILD_LENGTH, WHITESPACE_CHARACTERS } = require_constants();
	/**
	* Remembers the last two rows of digits so their characters need not be reread.
	* Positions start at -1 until a row has been found.
	*
	* @typedef {object} DigitRunCache
	* @property {number} start The first character of the most recently found row.
	* @property {number} end The position after that row's last character.
	* @property {number} previousStart The first character of the previous row.
	* @property {number} previousEnd The position after the previous row.
	*/
	const whitespace = /* @__PURE__ */ new Uint8Array(65536);
	for (const char of WHITESPACE_CHARACTERS) whitespace[char.charCodeAt(0)] = 1;
	/**
	* Checks whether a character is whitespace, like a space, tab, or newline.
	* Looking past the end of the string returns false.
	*
	* @param {string|undefined} char One character, or undefined past the string's end.
	* @returns {boolean} Whether the character is whitespace.
	* @example isWhitespace(' ') // true
	* @example isWhitespace('1') // false
	*/
	const isWhitespace = (char) => char !== void 0 && whitespace[char.charCodeAt(0)] === 1;
	/**
	* Checks for v, =, or whitespace before the version number.
	* These are historical version prefixes, not range operators:
	* < and > are handled separately, as are tilde and caret ranges.
	*
	* @param {string|undefined} char One character to check.
	* @returns {boolean} Whether the character can belong to a version prefix.
	* @example isVersionPrefix('=') // true
	* @example isVersionPrefix('>') // false
	*/
	const isVersionPrefix = (char) => char === "v" || char === "=" || isWhitespace(char);
	/**
	* Checks whether a character is one of the digits 0 through 9.
	*
	* @param {string|undefined} char One character to check.
	* @returns {boolean} Whether the character is an ASCII digit.
	* @example isDigit('7') // true
	* @example isDigit('.') // false
	*/
	const isDigit = (char) => char !== void 0 && char >= "0" && char <= "9";
	/**
	* Checks whether a character is an English letter, uppercase or lowercase.
	*
	* @param {string|undefined} char One character to check.
	* @returns {boolean} Whether the character is an ASCII letter.
	* @example isLetter('b') // true
	* @example isLetter('7') // false
	*/
	const isLetter = (char) => char !== void 0 && (char >= "a" && char <= "z" || char >= "A" && char <= "Z");
	/**
	* Checks for a letter, digit, or hyphen: the characters allowed inside
	* prerelease and build names such as beta-1.
	*
	* @param {string|undefined} char One character to check.
	* @returns {boolean} Whether the character can be part of an identifier.
	* @example isIdentifierCharacter('-') // true
	* @example isIdentifierCharacter('.') // false; dots separate identifiers
	*/
	const isIdentifierCharacter = (char) => isDigit(char) || isLetter(char) || char === "-";
	/**
	* Checks whether a version component can begin here: with a digit or
	* a wildcard such as x, X, or *.
	*
	* @param {string|undefined} char One character to check.
	* @returns {boolean} Whether a number or wildcard can start with this character.
	* @example isVersionStart('x') // true
	* @example isVersionStart('v') // false; v belongs to the prefix
	*/
	const isVersionStart = (char) => isDigit(char) || char === "x" || char === "X" || char === "*";
	/**
	* Finds the end of a row of digits, but returns no more than limit digits.
	* Remembers the last two rows so looking at them again does not reread them.
	*
	* @param {string} range The text to read; it is not changed.
	* @param {number} start The position of the first character to check.
	* @param {number} limit The most digit characters the returned match can include.
	* @param {DigitRunCache} digitRuns Shared cache of digit-run positions, updated in place.
	* @returns {number} The position after the matched digits, or start if none match.
	* @example findDigitsEndIndex('123abc', 0, 10, digitRuns) // 3, pointing at a
	* @example findDigitsEndIndex('123abc', 0, 2, digitRuns) // 2, pointing at the unread 3
	*/
	const findDigitsEndIndex = (range, start, limit, digitRuns) => {
		if (!isDigit(range[start])) return start;
		if (start >= digitRuns.start && start < digitRuns.end) return Math.min(start + limit, digitRuns.end);
		if (start >= digitRuns.previousStart && start < digitRuns.previousEnd) return Math.min(start + limit, digitRuns.previousEnd);
		let end = start + 1;
		while (isDigit(range[end])) end++;
		digitRuns.previousStart = digitRuns.start;
		digitRuns.previousEnd = digitRuns.end;
		digitRuns.start = start;
		digitRuns.end = end;
		return Math.min(start + limit, end);
	};
	/**
	* Reads a number using the old regex's length and leading-zero rules.
	* Strict mode reads just the first zero in 012; loose mode can read all three.
	*
	* @param {string} range The text to read; it is not changed.
	* @param {number} start The position where the number should begin.
	* @param {boolean} loose Whether to allow leading zeros.
	* @param {DigitRunCache} digitRuns Shared digit-run cache, updated as needed.
	* @returns {number} The position after the matched digits, not their numeric value.
	* @example findVersionNumberEndIndex('012', 0, false, digitRuns) // 1
	* @example findVersionNumberEndIndex('012', 0, true, digitRuns) // 3
	*/
	const findVersionNumberEndIndex = (range, start, loose, digitRuns) => {
		if (!loose && range[start] === "0") return start + 1;
		return findDigitsEndIndex(range, start, loose ? MAX_LENGTH : MAX_LENGTH + 1, digitRuns);
	};
	/**
	* Reads one piece of a prerelease name, such as beta or 1 in beta.1.
	* Tries the letter-or-hyphen form first, then the number-only form.
	*
	* @param {string} range The text to read; it is not changed.
	* @param {number} start The position where the identifier should begin.
	* @param {boolean} loose Whether numeric identifiers may have leading zeros.
	* @param {DigitRunCache} digitRuns Shared digit-run cache, updated as needed.
	* @returns {number} The position after the identifier, or start if none matches.
	* @example findPrereleaseIdentifierEndIndex('beta.1', 0, false, digitRuns) // 4, at the dot
	* @example findPrereleaseIdentifierEndIndex('001beta', 0, false, digitRuns) // 7
	*/
	const findPrereleaseIdentifierEndIndex = (range, start, loose, digitRuns) => {
		const digitsEnd = findDigitsEndIndex(range, start, MAX_LENGTH, digitRuns);
		if (isLetter(range[digitsEnd]) || range[digitsEnd] === "-") {
			let end = digitsEnd + 1;
			const limit = end + MAX_SAFE_BUILD_LENGTH;
			while (end < limit && isIdentifierCharacter(range[end])) end++;
			return end;
		}
		return findVersionNumberEndIndex(range, start, loose, digitRuns);
	};
	/**
	* Reads a prerelease suffix such as -beta.1, one dot-separated piece at a time.
	* Loose mode also allows the name without its opening hyphen.
	*
	* @param {string} range The text to read; it is not changed.
	* @param {number} start The position where the suffix should begin, including -.
	* @param {boolean} loose Whether the opening hyphen is optional and zeros allowed.
	* @param {DigitRunCache} digitRuns Shared digit-run cache, updated as needed.
	* @returns {number} The position after the matched suffix, or start if absent.
	* @example findPrereleaseEndIndex('-beta.1+sha', 0, false, digitRuns) // 7, at the plus
	* @example findPrereleaseEndIndex('beta', 0, false, digitRuns) // 0; no opening hyphen
	*/
	const findPrereleaseEndIndex = (range, start, loose, digitRuns) => {
		const hyphen = range[start] === "-";
		if (!loose && !hyphen) return start;
		const identifierStart = start + (hyphen ? 1 : 0);
		let end = findPrereleaseIdentifierEndIndex(range, identifierStart, loose, digitRuns);
		if (end === identifierStart) {
			if (!loose || !hyphen) return start;
			end = findPrereleaseIdentifierEndIndex(range, start, loose, digitRuns);
		}
		while (range[end] === ".") {
			const next = findPrereleaseIdentifierEndIndex(range, end + 1, loose, digitRuns);
			if (next === end + 1) break;
			end = next;
		}
		return end;
	};
	/**
	* Reads one build-name piece, such as sha or 123 in +sha.123.
	* Stops at a disallowed character or the old regex's length limit.
	*
	* @param {string} range The text to read; it is not changed.
	* @param {number} start The position where the identifier should begin.
	* @returns {number} The position after the identifier, or start if none matches.
	* @example findBuildIdentifierEndIndex('sha.123', 0) // 3, at the dot
	* @example findBuildIdentifierEndIndex('001', 0) // 3; leading zeros are allowed
	*/
	const findBuildIdentifierEndIndex = (range, start) => {
		let end = start;
		while (end - start < MAX_SAFE_BUILD_LENGTH && isIdentifierCharacter(range[end])) end++;
		return end;
	};
	/**
	* Reads optional build metadata such as +sha.123.
	* Leaves the position unchanged if there is no plus sign followed by a name.
	*
	* @param {string} range The text to read; it is not changed.
	* @param {number} start The position where the opening + should be.
	* @returns {number} The position after the matched metadata, or start if absent.
	* @example findBuildEndIndex('+sha.123 <2', 0) // 8, at the space
	* @example findBuildEndIndex('+', 0) // 0; a plus sign alone is not a match
	*/
	const findBuildEndIndex = (range, start) => {
		if (range[start] !== "+") return start;
		let end = findBuildIdentifierEndIndex(range, start + 1);
		if (end === start + 1) return start;
		while (range[end] === ".") {
			const next = findBuildIdentifierEndIndex(range, end + 1);
			if (next === end + 1) break;
			end = next;
		}
		return end;
	};
	/**
	* Reads three numbers separated by dots, then any prerelease and build suffixes.
	* Uses loose rules, so forms such as 01.02.03beta can match here.
	*
	* @param {string} range The text to read; it is not changed.
	* @param {number} start The position of the first number, after any prefix.
	* @param {DigitRunCache} digitRuns Shared digit-run cache, updated as needed.
	* @returns {number} The position after the version match, or start if none matches.
	* @example findLooseFullVersionEndIndex('1.2.3-beta+sha <2', 0, digitRuns) // 14
	* @example findLooseFullVersionEndIndex('1.2', 0, digitRuns) // 0; needs three numbers
	*/
	const findLooseFullVersionEndIndex = (range, start, digitRuns) => {
		let end = start;
		for (let component = 0; component < 3; component++) {
			const next = findVersionNumberEndIndex(range, end, true, digitRuns);
			if (next === end) return start;
			end = next;
			if (component < 2) {
				if (range[end] !== ".") return start;
				end++;
			}
		}
		const prereleaseEnd = findPrereleaseEndIndex(range, end, true, digitRuns);
		return findBuildEndIndex(range, prereleaseEnd);
	};
	/**
	* Reads one component of a partial or wildcard version, such as 2 or x in 2.x.
	* Numbers use strict leading-zero rules; wildcards take up one character.
	*
	* @param {string} range The text to read; it is not changed.
	* @param {number} start The position where the component should begin.
	* @param {DigitRunCache} digitRuns Shared digit-run cache, updated as needed.
	* @returns {number} The position after the component, or start if none matches.
	* @example findPartialVersionComponentEndIndex('2.x', 0, digitRuns) // 1, at the dot
	* @example findPartialVersionComponentEndIndex('2.x', 2, digitRuns) // 3, after x
	*/
	const findPartialVersionComponentEndIndex = (range, start, digitRuns) => {
		if (isDigit(range[start])) return findVersionNumberEndIndex(range, start, false, digitRuns);
		return isVersionStart(range[start]) ? start + 1 : start;
	};
	/**
	* Reads up to three components, allowing forms such as 1, 1.2, or 1.x.
	* After the third component, also reads any strict prerelease and build suffixes.
	*
	* @param {string} range The text to read; it is not changed.
	* @param {number} start The position of a number or wildcard, after any prefix.
	* @param {DigitRunCache} digitRuns Shared digit-run cache, updated as needed.
	* @returns {number} The position after the matched version text.
	* @example findPartialVersionEndIndex('1.x <2', 0, digitRuns) // 3, at the space
	* @example findPartialVersionEndIndex('1.', 0, digitRuns) // 1; the trailing dot is unread
	*/
	const findPartialVersionEndIndex = (range, start, digitRuns) => {
		let end = findPartialVersionComponentEndIndex(range, start, digitRuns);
		for (let component = 0; component < 2; component++) {
			if (range[end] !== ".") return end;
			const next = findPartialVersionComponentEndIndex(range, end + 1, digitRuns);
			if (next === end + 1) return end;
			end = next;
		}
		const prereleaseEnd = findPrereleaseEndIndex(range, end, false, digitRuns);
		return findBuildEndIndex(range, prereleaseEnd);
	};
	/**
	* Finds where a version match ends, without deciding whether the range is valid.
	* Tries a loose full version first, then a partial or wildcard version, just
	* like the old regex's LOOSEPLAIN and XRANGEPLAIN alternatives.
	*
	* @param {string} range The text to read; it is not changed.
	* @param {number} start The position of a number or wildcard, after any prefix.
	* @param {DigitRunCache} digitRuns Shared digit-run cache, updated as needed.
	* @returns {number} The position where scanning the next candidate can resume.
	* @example findVersionEndIndex('1.2.3 <2', 0, digitRuns) // 5, at the space
	* @example findVersionEndIndex('1.x <2', 0, digitRuns) // 3, at the space
	*/
	const findVersionEndIndex = (range, start, digitRuns) => {
		const fullVersionEnd = findLooseFullVersionEndIndex(range, start, digitRuns);
		return fullVersionEnd !== start ? fullVersionEnd : findPartialVersionEndIndex(range, start, digitRuns);
	};
	/**
	* Finds the one whitespace character the old replacement would remove.
	* Keeps leading whitespace, skips an optional operator, and checks immediately
	* after it. Returns -1 if there is nothing to remove.
	*
	* @param {string} range The text containing a candidate already found by the caller.
	* @param {number} matchStart The candidate's position, including leading whitespace.
	* @returns {number} The position of the removable whitespace, or -1 if absent.
	* @example findRemovableWhitespaceIndex(' > 1', 0) // 2; keep the space at position 0
	* @example findRemovableWhitespaceIndex('>1', 0) // -1
	*/
	const findRemovableWhitespaceIndex = (range, matchStart) => {
		let position = matchStart;
		if (isWhitespace(range[position])) position++;
		if (range[position] === "<" || range[position] === ">") position++;
		if (range[position] === "=") position++;
		return isWhitespace(range[position]) ? position : -1;
	};
	/**
	* Joins an operator to its version, turning > 1.2.3 into >1.2.3.
	* Copies everything else according to the old regex's matching rules.
	* Moves forward through prefixes and whole versions to avoid repeatedly
	* searching the same characters on long inputs.
	*
	* @param {string} range The range text to process; the original string is unchanged.
	* @returns {string} The range with matched operator whitespace removed.
	* @example trimComparatorWhitespace('> 1.2.3 < 2') // '>1.2.3 <2'
	* @example trimComparatorWhitespace('> invalid') // '> invalid'
	*/
	const trimComparatorWhitespace = (range) => {
		let result = "";
		let copyFrom = 0;
		let cursor = 0;
		const digitRuns = {
			start: -1,
			end: -1,
			previousStart: -1,
			previousEnd: -1
		};
		while (cursor < range.length) {
			const matchStart = cursor;
			if (range[cursor] === "<" || range[cursor] === ">") cursor++;
			else if (!isVersionPrefix(range[cursor]) && !isVersionStart(range[cursor])) {
				cursor++;
				continue;
			}
			while (cursor < range.length && isVersionPrefix(range[cursor])) cursor++;
			if (!isVersionStart(range[cursor])) continue;
			const whitespacePosition = findRemovableWhitespaceIndex(range, matchStart);
			if (whitespacePosition !== -1) {
				result += range.slice(copyFrom, whitespacePosition);
				copyFrom = whitespacePosition + 1;
			}
			cursor = findVersionEndIndex(range, cursor, digitRuns);
		}
		return result + range.slice(copyFrom);
	};
	module.exports = trimComparatorWhitespace;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/classes/range.js
var require_range = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const SPACE_CHARACTERS = /\s+/g;
	module.exports = class Range {
		constructor(range, options) {
			options = parseOptions(options);
			if (range instanceof Range) {
				if (range.loose === !!options.loose && range.includePrerelease === !!options.includePrerelease) return range;
				else return new Range(range.raw, options);
			}
			if (range instanceof Comparator) {
				this.raw = range.value;
				this.set = [[range]];
				this.formatted = void 0;
				return this;
			}
			this.options = options;
			this.loose = !!options.loose;
			this.includePrerelease = !!options.includePrerelease;
			this.raw = range.trim().replace(SPACE_CHARACTERS, " ");
			this.set = this.raw.split("||").map((r) => this.parseRange(r.trim())).filter((c) => c.length);
			if (!this.set.length) throw new TypeError(`Invalid SemVer Range: ${this.raw}`);
			if (this.set.length > 1) {
				const first = this.set[0];
				this.set = this.set.filter((c) => !isNullSet(c[0]));
				if (this.set.length === 0) this.set = [first];
				else if (this.set.length > 1) {
					for (const c of this.set) if (c.length === 1 && isAny(c[0])) {
						this.set = [c];
						break;
					}
				}
			}
			this.formatted = void 0;
		}
		get range() {
			if (this.formatted === void 0) {
				this.formatted = "";
				for (let i = 0; i < this.set.length; i++) {
					if (i > 0) this.formatted += "||";
					const comps = this.set[i];
					for (let k = 0; k < comps.length; k++) {
						if (k > 0) this.formatted += " ";
						this.formatted += comps[k].toString().trim();
					}
				}
			}
			return this.formatted;
		}
		format() {
			return this.range;
		}
		toString() {
			return this.range;
		}
		parseRange(range) {
			range = range.replace(BUILDSTRIPRE, "");
			const memoKey = ((this.options.includePrerelease && FLAG_INCLUDE_PRERELEASE) | (this.options.loose && FLAG_LOOSE)) + ":" + range;
			const cached = cache.get(memoKey);
			if (cached) return cached;
			const loose = this.options.loose;
			const hr = loose ? re[t.HYPHENRANGELOOSE] : re[t.HYPHENRANGE];
			range = range.replace(hr, hyphenReplace(this.options.includePrerelease));
			debug("hyphen replace", range);
			range = trimComparatorWhitespace(range);
			debug("comparator trim", range);
			range = range.replace(re[t.TILDETRIM], tildeTrimReplace);
			debug("tilde trim", range);
			range = range.replace(re[t.CARETTRIM], caretTrimReplace);
			debug("caret trim", range);
			let rangeList = range.split(" ").map((comp) => parseComparator(comp, this.options)).join(" ").split(/\s+/).map((comp) => replaceGTE0(comp, this.options));
			if (loose) rangeList = rangeList.filter((comp) => {
				debug("loose invalid filter", comp, this.options);
				return !!comp.match(re[t.COMPARATORLOOSE]);
			});
			debug("range list", rangeList);
			const rangeMap = /* @__PURE__ */ new Map();
			const comparators = rangeList.map((comp) => new Comparator(comp, this.options));
			for (const comp of comparators) {
				if (isNullSet(comp)) return [comp];
				rangeMap.set(comp.value, comp);
			}
			if (rangeMap.size > 1 && rangeMap.has("")) rangeMap.delete("");
			const result = [...rangeMap.values()];
			cache.set(memoKey, result);
			return result;
		}
		intersects(range, options) {
			if (!(range instanceof Range)) throw new TypeError("a Range is required");
			return this.set.some((thisComparators) => {
				return isSatisfiable(thisComparators, options) && range.set.some((rangeComparators) => {
					return isSatisfiable(rangeComparators, options) && thisComparators.every((thisComparator) => {
						return rangeComparators.every((rangeComparator) => {
							return thisComparator.intersects(rangeComparator, options);
						});
					});
				});
			});
		}
		test(version) {
			if (!version) return false;
			if (typeof version === "string") try {
				version = new SemVer(version, this.options);
			} catch (er) {
				return false;
			}
			for (let i = 0; i < this.set.length; i++) if (testSet(this.set[i], version, this.options)) return true;
			return false;
		}
	};
	const cache = new (require_lrucache())();
	const parseOptions = require_parse_options();
	const Comparator = require_comparator();
	const debug = require_debug();
	const SemVer = require_semver$1();
	const trimComparatorWhitespace = require_trim_comparator_whitespace();
	const { safeRe: re, src, t, tildeTrimReplace, caretTrimReplace } = require_re();
	const { FLAG_INCLUDE_PRERELEASE, FLAG_LOOSE } = require_constants();
	const BUILDSTRIPRE = new RegExp(src[t.BUILD], "g");
	const isNullSet = (c) => c.value === "<0.0.0-0";
	const isAny = (c) => c.value === "";
	const isSatisfiable = (comparators, options) => {
		let result = true;
		const remainingComparators = comparators.slice();
		let testComparator = remainingComparators.pop();
		while (result && remainingComparators.length) {
			result = remainingComparators.every((otherComparator) => {
				return testComparator.intersects(otherComparator, options);
			});
			testComparator = remainingComparators.pop();
		}
		return result;
	};
	const parseComparator = (comp, options) => {
		comp = comp.replace(re[t.BUILD], "");
		debug("comp", comp, options);
		comp = replaceCarets(comp, options);
		debug("caret", comp);
		comp = replaceTildes(comp, options);
		debug("tildes", comp);
		comp = replaceXRanges(comp, options);
		debug("xrange", comp);
		comp = replaceStars(comp, options);
		debug("stars", comp);
		return comp;
	};
	const isX = (id) => !id || id.toLowerCase() === "x" || id === "*";
	const invalidXRangeOrder = (M, m, p) => isX(M) && !isX(m) || isX(m) && p && !isX(p);
	const replaceTildes = (comp, options) => {
		return comp.trim().split(/\s+/).map((c) => replaceTilde(c, options)).join(" ");
	};
	const replaceTilde = (comp, options) => {
		const r = options.loose ? re[t.TILDELOOSE] : re[t.TILDE];
		const z = options.includePrerelease ? "-0" : "";
		return comp.replace(r, (_, M, m, p, pr) => {
			debug("tilde", comp, _, M, m, p, pr);
			let ret;
			if (isX(M)) ret = "";
			else if (isX(m)) ret = `>=${M}.0.0${z} <${+M + 1}.0.0-0`;
			else if (isX(p)) ret = `>=${M}.${m}.0${z} <${M}.${+m + 1}.0-0`;
			else if (pr) {
				debug("replaceTilde pr", pr);
				ret = `>=${M}.${m}.${p}-${pr} <${M}.${+m + 1}.0-0`;
			} else ret = `>=${M}.${m}.${p} <${M}.${+m + 1}.0-0`;
			debug("tilde return", ret);
			return ret;
		});
	};
	const replaceCarets = (comp, options) => {
		return comp.trim().split(/\s+/).map((c) => replaceCaret(c, options)).join(" ");
	};
	const replaceCaret = (comp, options) => {
		debug("caret", comp, options);
		const r = options.loose ? re[t.CARETLOOSE] : re[t.CARET];
		const z = options.includePrerelease ? "-0" : "";
		return comp.replace(r, (_, M, m, p, pr) => {
			debug("caret", comp, _, M, m, p, pr);
			let ret;
			if (isX(M)) ret = "";
			else if (isX(m)) ret = `>=${M}.0.0${z} <${+M + 1}.0.0-0`;
			else if (isX(p)) {
				if (M === "0") ret = `>=${M}.${m}.0${z} <${M}.${+m + 1}.0-0`;
				else ret = `>=${M}.${m}.0${z} <${+M + 1}.0.0-0`;
			} else if (pr) {
				debug("replaceCaret pr", pr);
				if (M === "0") {
					if (m === "0") ret = `>=${M}.${m}.${p}-${pr} <${M}.${m}.${+p + 1}-0`;
					else ret = `>=${M}.${m}.${p}-${pr} <${M}.${+m + 1}.0-0`;
				} else ret = `>=${M}.${m}.${p}-${pr} <${+M + 1}.0.0-0`;
			} else {
				debug("no pr");
				if (M === "0") {
					if (m === "0") ret = `>=${M}.${m}.${p} <${M}.${m}.${+p + 1}-0`;
					else ret = `>=${M}.${m}.${p} <${M}.${+m + 1}.0-0`;
				} else ret = `>=${M}.${m}.${p} <${+M + 1}.0.0-0`;
			}
			debug("caret return", ret);
			return ret;
		});
	};
	const replaceXRanges = (comp, options) => {
		debug("replaceXRanges", comp, options);
		return comp.split(/\s+/).map((c) => replaceXRange(c, options)).join(" ");
	};
	const replaceXRange = (comp, options) => {
		comp = comp.trim();
		const r = options.loose ? re[t.XRANGELOOSE] : re[t.XRANGE];
		return comp.replace(r, (ret, gtlt, M, m, p, pr) => {
			debug("xRange", comp, ret, gtlt, M, m, p, pr);
			if (invalidXRangeOrder(M, m, p)) return comp;
			const xM = isX(M);
			const xm = xM || isX(m);
			const xp = xm || isX(p);
			const anyX = xp;
			if (gtlt === "=" && anyX) gtlt = "";
			pr = options.includePrerelease ? "-0" : "";
			if (xM) {
				if (gtlt === ">" || gtlt === "<") ret = "<0.0.0-0";
				else ret = "*";
			} else if (gtlt && anyX) {
				if (xm) m = 0;
				p = 0;
				if (gtlt === ">") {
					gtlt = ">=";
					if (xm) {
						M = +M + 1;
						m = 0;
						p = 0;
					} else {
						m = +m + 1;
						p = 0;
					}
				} else if (gtlt === "<=") {
					gtlt = "<";
					if (xm) M = +M + 1;
					else m = +m + 1;
				}
				if (gtlt === "<") pr = "-0";
				ret = `${gtlt + M}.${m}.${p}${pr}`;
			} else if (xm) ret = `>=${M}.0.0${pr} <${+M + 1}.0.0-0`;
			else if (xp) ret = `>=${M}.${m}.0${pr} <${M}.${+m + 1}.0-0`;
			debug("xRange return", ret);
			return ret;
		});
	};
	const replaceStars = (comp, options) => {
		debug("replaceStars", comp, options);
		return comp.trim().replace(re[t.STAR], "");
	};
	const replaceGTE0 = (comp, options) => {
		debug("replaceGTE0", comp, options);
		return comp.trim().replace(re[options.includePrerelease ? t.GTE0PRE : t.GTE0], "");
	};
	const hyphenReplace = (incPr) => ($0, from, fM, fm, fp, fpr, fb, to, tM, tm, tp, tpr) => {
		if (isX(fM)) from = "";
		else if (isX(fm)) from = `>=${fM}.0.0${incPr ? "-0" : ""}`;
		else if (isX(fp)) from = `>=${fM}.${fm}.0${incPr ? "-0" : ""}`;
		else if (fpr) from = `>=${from}`;
		else from = `>=${from}${incPr ? "-0" : ""}`;
		if (isX(tM)) to = "";
		else if (isX(tm)) to = `<${+tM + 1}.0.0-0`;
		else if (isX(tp)) to = `<${tM}.${+tm + 1}.0-0`;
		else if (tpr) to = `<=${tM}.${tm}.${tp}-${tpr}`;
		else if (incPr) to = `<${tM}.${tm}.${+tp + 1}-0`;
		else to = `<=${to}`;
		return `${from} ${to}`.trim();
	};
	const testSet = (set, version, options) => {
		for (let i = 0; i < set.length; i++) if (!set[i].test(version)) return false;
		if (version.prerelease.length && !options.includePrerelease) {
			for (let i = 0; i < set.length; i++) {
				debug(set[i].semver);
				if (set[i].semver === Comparator.ANY) continue;
				if (set[i].semver.prerelease.length > 0) {
					const allowed = set[i].semver;
					if (allowed.major === version.major && allowed.minor === version.minor && allowed.patch === version.patch) return true;
				}
			}
			return false;
		}
		return true;
	};
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/classes/comparator.js
var require_comparator = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const ANY = Symbol("SemVer ANY");
	module.exports = class Comparator {
		static get ANY() {
			return ANY;
		}
		constructor(comp, options) {
			options = parseOptions(options);
			if (comp instanceof Comparator) {
				if (comp.loose === !!options.loose) return comp;
				else comp = comp.value;
			}
			comp = comp.trim().split(/\s+/).join(" ");
			debug("comparator", comp, options);
			this.options = options;
			this.loose = !!options.loose;
			this.parse(comp);
			if (this.semver === ANY) this.value = "";
			else this.value = this.operator + this.semver.version;
			debug("comp", this);
		}
		parse(comp) {
			const r = this.options.loose ? re[t.COMPARATORLOOSE] : re[t.COMPARATOR];
			const m = comp.match(r);
			if (!m) throw new TypeError(`Invalid comparator: ${comp}`);
			this.operator = m[1] !== void 0 ? m[1] : "";
			if (this.operator === "=") this.operator = "";
			if (!m[2]) this.semver = ANY;
			else this.semver = new SemVer(m[2], this.options.loose);
		}
		toString() {
			return this.value;
		}
		test(version) {
			debug("Comparator.test", version, this.options.loose);
			if (this.semver === ANY || version === ANY) return true;
			if (typeof version === "string") try {
				version = new SemVer(version, this.options);
			} catch (er) {
				return false;
			}
			return cmp(version, this.operator, this.semver, this.options);
		}
		intersects(comp, options) {
			if (!(comp instanceof Comparator)) throw new TypeError("a Comparator is required");
			if (this.operator === "") {
				if (this.value === "") return true;
				return new Range(comp.value, options).test(this.value);
			} else if (comp.operator === "") {
				if (comp.value === "") return true;
				return new Range(this.value, options).test(comp.semver);
			}
			options = parseOptions(options);
			if (options.includePrerelease && (this.value === "<0.0.0-0" || comp.value === "<0.0.0-0")) return false;
			if (!options.includePrerelease && (this.value.startsWith("<0.0.0") || comp.value.startsWith("<0.0.0"))) return false;
			if (this.operator.startsWith(">") && comp.operator.startsWith(">")) return true;
			if (this.operator.startsWith("<") && comp.operator.startsWith("<")) return true;
			if (this.semver.version === comp.semver.version && this.operator.includes("=") && comp.operator.includes("=")) return true;
			if (cmp(this.semver, "<", comp.semver, options) && this.operator.startsWith(">") && comp.operator.startsWith("<")) return true;
			if (cmp(this.semver, ">", comp.semver, options) && this.operator.startsWith("<") && comp.operator.startsWith(">")) return true;
			return false;
		}
	};
	const parseOptions = require_parse_options();
	const { safeRe: re, t } = require_re();
	const cmp = require_cmp();
	const debug = require_debug();
	const SemVer = require_semver$1();
	const Range = require_range();
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/functions/satisfies.js
var require_satisfies = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const Range = require_range();
	const satisfies = (version, range, options) => {
		try {
			range = new Range(range, options);
		} catch (er) {
			return false;
		}
		return range.test(version);
	};
	module.exports = satisfies;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/ranges/to-comparators.js
var require_to_comparators = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const Range = require_range();
	const toComparators = (range, options) => new Range(range, options).set.map((comp) => comp.map((c) => c.value).join(" ").trim().split(" "));
	module.exports = toComparators;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/ranges/max-satisfying.js
var require_max_satisfying = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const SemVer = require_semver$1();
	const Range = require_range();
	const maxSatisfying = (versions, range, options) => {
		let max = null;
		let maxSV = null;
		let rangeObj = null;
		try {
			rangeObj = new Range(range, options);
		} catch (er) {
			return null;
		}
		versions.forEach((v) => {
			if (rangeObj.test(v)) {
				if (!max || maxSV.compare(v) === -1) {
					max = v;
					maxSV = new SemVer(max, options);
				}
			}
		});
		return max;
	};
	module.exports = maxSatisfying;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/ranges/min-satisfying.js
var require_min_satisfying = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const SemVer = require_semver$1();
	const Range = require_range();
	const minSatisfying = (versions, range, options) => {
		let min = null;
		let minSV = null;
		let rangeObj = null;
		try {
			rangeObj = new Range(range, options);
		} catch (er) {
			return null;
		}
		versions.forEach((v) => {
			if (rangeObj.test(v)) {
				if (!min || minSV.compare(v) === 1) {
					min = v;
					minSV = new SemVer(min, options);
				}
			}
		});
		return min;
	};
	module.exports = minSatisfying;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/ranges/min-version.js
var require_min_version = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const SemVer = require_semver$1();
	const Range = require_range();
	const gt = require_gt();
	const minVersion = (range, loose) => {
		range = new Range(range, loose);
		let minver = new SemVer("0.0.0");
		if (range.test(minver)) return minver;
		minver = new SemVer("0.0.0-0");
		if (range.test(minver)) return minver;
		minver = null;
		for (let i = 0; i < range.set.length; ++i) {
			const comparators = range.set[i];
			let setMin = null;
			comparators.forEach((comparator) => {
				const compver = new SemVer(comparator.semver.version);
				switch (comparator.operator) {
					case ">":
						if (compver.prerelease.length === 0) compver.patch++;
						else compver.prerelease.push(0);
						compver.raw = compver.format();
					case "":
					case ">=":
						if (!setMin || gt(compver, setMin)) setMin = compver;
						break;
					case "<":
					case "<=": break;
					/* istanbul ignore next */
					default: throw new Error(`Unexpected operation: ${comparator.operator}`);
				}
			});
			if (setMin && (!minver || gt(minver, setMin))) minver = setMin;
		}
		if (minver && range.test(minver)) return minver;
		return null;
	};
	module.exports = minVersion;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/ranges/valid.js
var require_valid = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const Range = require_range();
	const validRange = (range, options) => {
		try {
			return new Range(range, options).range || "*";
		} catch (er) {
			return null;
		}
	};
	module.exports = validRange;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/ranges/outside.js
var require_outside = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const SemVer = require_semver$1();
	const Comparator = require_comparator();
	const { ANY } = Comparator;
	const Range = require_range();
	const satisfies = require_satisfies();
	const gt = require_gt();
	const lt = require_lt();
	const lte = require_lte();
	const gte = require_gte();
	const outside = (version, range, hilo, options) => {
		version = new SemVer(version, options);
		range = new Range(range, options);
		let gtfn;
		let ltefn;
		let ltfn;
		let comp;
		let ecomp;
		switch (hilo) {
			case ">":
				gtfn = gt;
				ltefn = lte;
				ltfn = lt;
				comp = ">";
				ecomp = ">=";
				break;
			case "<":
				gtfn = lt;
				ltefn = gte;
				ltfn = gt;
				comp = "<";
				ecomp = "<=";
				break;
			default: throw new TypeError("Must provide a hilo val of \"<\" or \">\"");
		}
		if (satisfies(version, range, options)) return false;
		for (let i = 0; i < range.set.length; ++i) {
			const comparators = range.set[i];
			let high = null;
			let low = null;
			comparators.forEach((comparator) => {
				if (comparator.semver === ANY) comparator = new Comparator(">=0.0.0");
				high = high || comparator;
				low = low || comparator;
				if (gtfn(comparator.semver, high.semver, options)) high = comparator;
				else if (ltfn(comparator.semver, low.semver, options)) low = comparator;
			});
			if (high.operator === comp || high.operator === ecomp) return false;
			if ((!low.operator || low.operator === comp) && ltefn(version, low.semver)) return false;
			else if (low.operator === ecomp && ltfn(version, low.semver)) return false;
		}
		return true;
	};
	module.exports = outside;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/ranges/gtr.js
var require_gtr = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const outside = require_outside();
	const gtr = (version, range, options) => outside(version, range, ">", options);
	module.exports = gtr;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/ranges/ltr.js
var require_ltr = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const outside = require_outside();
	const ltr = (version, range, options) => outside(version, range, "<", options);
	module.exports = ltr;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/ranges/intersects.js
var require_intersects = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const Range = require_range();
	const intersects = (r1, r2, options) => {
		r1 = new Range(r1, options);
		r2 = new Range(r2, options);
		return r1.intersects(r2, options);
	};
	module.exports = intersects;
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/ranges/simplify.js
var require_simplify = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const satisfies = require_satisfies();
	const compare = require_compare();
	module.exports = (versions, range, options) => {
		const set = [];
		let first = null;
		let prev = null;
		const v = versions.sort((a, b) => compare(a, b, options));
		for (const version of v) if (satisfies(version, range, options)) {
			prev = version;
			if (!first) first = version;
		} else {
			if (prev) set.push([first, prev]);
			prev = null;
			first = null;
		}
		if (first) set.push([first, null]);
		const ranges = [];
		for (const [min, max] of set) if (min === max) ranges.push(min);
		else if (!max && min === v[0]) ranges.push("*");
		else if (!max) ranges.push(`>=${min}`);
		else if (min === v[0]) ranges.push(`<=${max}`);
		else ranges.push(`${min} - ${max}`);
		const simplified = ranges.join(" || ");
		const original = typeof range.raw === "string" ? range.raw : String(range);
		return simplified.length < original.length ? simplified : range;
	};
}));
// node_modules/.store/semver@7.8.6/node_modules/semver/ranges/subset.js
var require_subset = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	const Range = require_range();
	const Comparator = require_comparator();
	const { ANY } = Comparator;
	const satisfies = require_satisfies();
	const compare = require_compare();
	const subset = (sub, dom, options = {}) => {
		if (sub === dom) return true;
		sub = new Range(sub, options);
		dom = new Range(dom, options);
		let sawNonNull = false;
		OUTER: for (const simpleSub of sub.set) {
			for (const simpleDom of dom.set) {
				const isSub = simpleSubset(simpleSub, simpleDom, options);
				sawNonNull = sawNonNull || isSub !== null;
				if (isSub) continue OUTER;
			}
			if (sawNonNull) return false;
		}
		return true;
	};
	const minimumVersionWithPreRelease = [new Comparator(">=0.0.0-0")];
	const minimumVersion = [new Comparator(">=0.0.0")];
	const simpleSubset = (sub, dom, options) => {
		if (sub === dom) return true;
		if (sub.length === 1 && sub[0].semver === ANY) {
			if (dom.length === 1 && dom[0].semver === ANY) return true;
			else if (options.includePrerelease) sub = minimumVersionWithPreRelease;
			else sub = minimumVersion;
		}
		if (dom.length === 1 && dom[0].semver === ANY) {
			if (options.includePrerelease) return true;
			else dom = minimumVersion;
		}
		const eqSet = /* @__PURE__ */ new Set();
		let gt;
		let lt;
		for (const c of sub) if (c.operator === ">" || c.operator === ">=") gt = higherGT(gt, c, options);
		else if (c.operator === "<" || c.operator === "<=") lt = lowerLT(lt, c, options);
		else eqSet.add(c.semver);
		if (eqSet.size > 1) return null;
		let gtltComp;
		if (gt && lt) {
			gtltComp = compare(gt.semver, lt.semver, options);
			if (gtltComp > 0) return null;
			else if (gtltComp === 0 && (gt.operator !== ">=" || lt.operator !== "<=")) return null;
		}
		for (const eq of eqSet) {
			if (gt && !satisfies(eq, String(gt), options)) return null;
			if (lt && !satisfies(eq, String(lt), options)) return null;
			for (const c of dom) if (!satisfies(eq, String(c), options)) return false;
			return true;
		}
		let higher;
		let lower;
		let hasDomLT;
		let hasDomGT;
		let needDomLTPre = lt && !options.includePrerelease && lt.semver.prerelease.length ? lt.semver : false;
		let needDomGTPre = gt && !options.includePrerelease && gt.semver.prerelease.length ? gt.semver : false;
		if (needDomLTPre && needDomLTPre.prerelease.length === 1 && lt.operator === "<" && needDomLTPre.prerelease[0] === 0) needDomLTPre = false;
		for (const c of dom) {
			hasDomGT = hasDomGT || c.operator === ">" || c.operator === ">=";
			hasDomLT = hasDomLT || c.operator === "<" || c.operator === "<=";
			if (gt) {
				if (needDomGTPre) {
					if (c.semver.prerelease && c.semver.prerelease.length && c.semver.major === needDomGTPre.major && c.semver.minor === needDomGTPre.minor && c.semver.patch === needDomGTPre.patch) needDomGTPre = false;
				}
				if (c.operator === ">" || c.operator === ">=") {
					higher = higherGT(gt, c, options);
					if (higher === c && higher !== gt) return false;
				} else if (gt.operator === ">=" && !c.test(gt.semver)) return false;
			}
			if (lt) {
				if (needDomLTPre) {
					if (c.semver.prerelease && c.semver.prerelease.length && c.semver.major === needDomLTPre.major && c.semver.minor === needDomLTPre.minor && c.semver.patch === needDomLTPre.patch) needDomLTPre = false;
				}
				if (c.operator === "<" || c.operator === "<=") {
					lower = lowerLT(lt, c, options);
					if (lower === c && lower !== lt) return false;
				} else if (lt.operator === "<=" && !c.test(lt.semver)) return false;
			}
			if (!c.operator && (lt || gt) && gtltComp !== 0) return false;
		}
		if (gt && hasDomLT && !lt && gtltComp !== 0) return false;
		if (lt && hasDomGT && !gt && gtltComp !== 0) return false;
		if (needDomGTPre || needDomLTPre) return false;
		return true;
	};
	const higherGT = (a, b, options) => {
		if (!a) return b;
		const comp = compare(a.semver, b.semver, options);
		return comp > 0 ? a : comp < 0 ? b : b.operator === ">" && a.operator === ">=" ? b : a;
	};
	const lowerLT = (a, b, options) => {
		if (!a) return b;
		const comp = compare(a.semver, b.semver, options);
		return comp < 0 ? a : comp > 0 ? b : b.operator === "<" && a.operator === "<=" ? b : a;
	};
	module.exports = subset;
}));
// src/version/server.ts
var import_semver = /* @__PURE__ */ __toESM((/* @__PURE__ */ __commonJSMin(((exports, module) => {
	const internalRe = require_re();
	const constants = require_constants();
	const SemVer = require_semver$1();
	const identifiers = require_identifiers();
	module.exports = {
		parse: require_parse(),
		valid: require_valid$1(),
		clean: require_clean(),
		inc: require_inc(),
		diff: require_diff(),
		major: require_major(),
		minor: require_minor(),
		patch: require_patch(),
		prerelease: require_prerelease(),
		compare: require_compare(),
		rcompare: require_rcompare(),
		compareLoose: require_compare_loose(),
		compareBuild: require_compare_build(),
		sort: require_sort(),
		rsort: require_rsort(),
		gt: require_gt(),
		lt: require_lt(),
		eq: require_eq(),
		neq: require_neq(),
		gte: require_gte(),
		lte: require_lte(),
		cmp: require_cmp(),
		coerce: require_coerce(),
		truncate: require_truncate(),
		Comparator: require_comparator(),
		Range: require_range(),
		satisfies: require_satisfies(),
		toComparators: require_to_comparators(),
		maxSatisfying: require_max_satisfying(),
		minSatisfying: require_min_satisfying(),
		minVersion: require_min_version(),
		validRange: require_valid(),
		outside: require_outside(),
		gtr: require_gtr(),
		ltr: require_ltr(),
		intersects: require_intersects(),
		simplifyRange: require_simplify(),
		subset: require_subset(),
		SemVer,
		re: internalRe.re,
		src: internalRe.src,
		tokens: internalRe.t,
		SEMVER_SPEC_VERSION: constants.SEMVER_SPEC_VERSION,
		RELEASE_TYPES: constants.RELEASE_TYPES,
		compareIdentifiers: identifiers.compareIdentifiers,
		rcompareIdentifiers: identifiers.rcompareIdentifiers
	};
})))(), 1);
function normalizeRange(version = "") {
	const trimmed = version.trim();
	return import_semver.default.valid(trimmed) ? `^${import_semver.default.clean(trimmed)}` : import_semver.default.validRange(trimmed);
}
function checkResourceDependencies(resource) {
	const dependencies = GetNumResourceMetadata(resource, "fx_dependencie");
	if (!dependencies) return;
	const errors = [];
	for (let index = 0; index < dependencies; index++) {
		const metadata = GetResourceMetadata(resource, "fx_dependencie", index);
		const [dependency, version] = metadata.split(":", 2);
		const range = normalizeRange(version);
		if (!dependency || !range) {
			errors.push(Locale("dependencies.invalid_range", resource, metadata));
			continue;
		}
		const currentVersion = GetResourceMetadata(dependency, "version", 0);
		if (!import_semver.default.valid(currentVersion)) {
			errors.push(Locale("dependencies.invalid_version", dependency, String(currentVersion)));
			continue;
		}
		if (!import_semver.default.satisfies(currentVersion, range)) {
			errors.push(Locale("dependencies.incompatible_version", dependency, currentVersion, resource, import_semver.default.validRange(range)));
			continue;
		}
	}
	if (!errors.length) return;
	const url = GetResourceMetadata(resource, "repository", 0) || GetResourceMetadata(resource, "url", 0);
	if (url) errors.push(`  - ${url}`);
	console.log(`^1${errors.join("\n")}^0`);
	if (cache.resource !== resource) StopResource(resource);
}
on("onServerResourceStart", checkResourceDependencies);
// src/database/server/kvp.ts
var KvpStore = class {
	table;
	id_col;
	constructor(table, id_col = `${table}_id`) {
		this.table = `${table}_kvp`;
		this.id_col = id_col;
		db.exec(`
      CREATE TABLE IF NOT EXISTS "${this.table}"(
        "${this.id_col}" INTEGER NOT NULL,
        "key" TEXT NOT NULL,
        "value" TEXT NOT NULL,
        PRIMARY KEY("${this.id_col}", "key"),
        FOREIGN KEY("${this.id_col}") REFERENCES "${table}"("id")
          ON UPDATE CASCADE
          ON DELETE CASCADE
      );
    `);
	}
	set(charId, key, value) {
		return db.run(`
        INSERT INTO ${this.table} (${this.id_col}, key, value)
          VALUES (?, ?, ?)
        ON CONFLICT (${this.id_col}, key) DO
          UPDATE SET value = excluded.value;
    `, charId, key, encode(value))?.changes > 0;
	}
	get(charId, ...keys) {
		const filter = keys.length ? ` AND key IN (${keys.map(() => "?").join(", ")})` : "";
		const { data } = db.get(`SELECT json_group_object(key, json(value)) AS data
     FROM ${this.table}
     WHERE ${this.id_col} = ?${filter}`, charId, ...keys);
		return decode(data);
	}
};
// src/convars/server.ts
const SV_LAN = GetConvarBool("SV_LAN", false);
GetConvar("ox_db", ":memory:");
// \0@oxc-project+runtime@0.157.0/helpers/esm/decorate.js
function __decorate(decorators, target, key, desc) {
	var c = arguments.length;
	var r = c < 3 ? target : desc === null ? desc = Object.getOwnPropertyDescriptor(target, key) : desc;
	var d;
	if (typeof Reflect === "object" && typeof Reflect.decorate === "function") r = Reflect.decorate(decorators, target, key, desc);
	else for (var i = decorators.length - 1; i >= 0; i--) if (d = decorators[i]) r = (c < 3 ? d(r) : c > 3 ? d(target, key, r) : d(target, key)) || r;
	return c > 3 && r && Object.defineProperty(target, key, r), r;
}
// src/classes/user/server.ts
const banDateFormat = new Intl.DateTimeFormat("en-GB", {
	dateStyle: "long",
	timeStyle: "short",
	timeZone: "UTC"
});
const banUserIdsSql = `
  SELECT ?1
  UNION ALL
  SELECT user_id FROM user_tokens
  WHERE token IN (SELECT token FROM user_tokens WHERE user_id = ?1)
`;
function GetPlayerLicense(playerId) {
	const license = GetPlayerIdentifierByType(playerId, "license");
	if (license) return license;
	if (SV_LAN) return `temp${GetHashKey(GetPlayerIdentifierByType(playerId, "ip")).toString(16).padStart(36, "0")}`;
	throw new Error(`player:${playerId} has no valid license.`);
}
/**
* A persistent account associated with a player's game license.
*/
var User = class User extends RemoteClassProvider {
	static active = /* @__PURE__ */ new Map();
	static playerIds = /* @__PURE__ */ new Map();
	static kvp = new KvpStore("user");
	static fromId(userId) {
		if (!userId) throw new Error(`Invalid User identifier '${userId}'.`);
		const user = User.getCached(userId);
		if (user) return user;
		const license = db.get`
      SELECT license FROM user WHERE id = ${userId}
    `?.license;
		if (!license) throw new Error(`User<${userId}> does not exist.`);
		return User.load(license);
	}
	static fromLicense(license) {
		const active = User.active.get(license);
		if (active) return active;
		const id = db.get`SELECT id FROM user WHERE license = ${license}`?.id;
		return (id ? User.getCached(id) : void 0) ?? User.load(license);
	}
	static load(license) {
		const { id } = db.get`
      INSERT INTO user (license, last_seen) VALUES (${license}, unixepoch())
      ON CONFLICT (license) DO UPDATE SET last_seen = unixepoch()
      RETURNING id
    `;
		return User.intern(id, () => new User(license, id));
	}
	static getOnline(playerId) {
		return User.playerIds.get(playerId);
	}
	static setOnline(playerId) {
		if (!Number.isSafeInteger(playerId) || playerId < 1) throw new Error(`Invalid player ID '${playerId}'.`);
		const online = User.getOnline(playerId);
		if (online) return online;
		const user = User.fromLicense(GetPlayerLicense(playerId));
		if (user.playerId) User.setOffline(user.playerId);
		if (User.getOnline(playerId) === user) return user;
		if (user.playerId || User.getOnline(playerId)) throw new Error(`Session changed while setting User<${user.id}> online for player ${playerId}.`);
		const player = Player.fromId(playerId);
		user.playerId = playerId;
		User.active.set(user.license, user);
		User.playerIds.set(playerId, user);
		player.sets("ox_user_id", user.id);
		if (User.getOnline(playerId) === user) emit("userSessionStart", playerId, user.id);
		return user;
	}
	static setOffline(playerId) {
		const user = User.getOnline(playerId);
		if (!user) return;
		delete user.playerId;
		User.active.delete(user.license);
		User.playerIds.delete(playerId);
		emit("userSessionEnd", playerId, user.id);
	}
	id;
	license;
	playerId;
	constructor(license, id) {
		super();
		this.id = id;
		this.license = license;
	}
	addTokens(tokens) {
		if (!tokens.length) return;
		db.run`
      INSERT OR IGNORE INTO user_tokens (user_id, token, last_seen)
      SELECT ${this.id}, value, unixepoch() FROM json_each(${JSON.stringify(tokens)})
    `;
	}
	set(key, value) {
		return User.kvp.set(this.id, key, value);
	}
	get(...keys) {
		return User.kvp.get(this.id, ...keys);
	}
	getCharacterIds() {
		return db.all`SELECT id FROM character WHERE user_id = ${this.id} ORDER BY id`.map(({ id }) => id);
	}
	isBanned() {
		return db.get(`
      SELECT EXISTS (
        SELECT 1 FROM user_bans
        WHERE user_id IN (${banUserIdsSql})
          AND (expires_at IS NULL OR expires_at > unixepoch())
      ) AS banned
      `, this.id)?.banned === 1;
	}
	getBans(filter = "all") {
		if (filter !== "all" && filter !== "active" && !(typeof filter === "number" && Number.isSafeInteger(filter))) throw new TypeError("Expected 'all', 'active', or a whole-number ban record limit.");
		const limit = typeof filter === "number" ? filter : -1;
		return db.all(`
      SELECT user_id, reason, banned_at, expires_at FROM user_bans
      WHERE user_id IN (${banUserIdsSql})
        AND (?2 = 0 OR expires_at IS NULL OR expires_at > unixepoch())
      ORDER BY banned_at DESC, rowid DESC
      LIMIT ?3
      `, this.id, filter === "active" ? 1 : 0, limit);
	}
	formatBanMessage() {
		const bans = this.getBans("active");
		const [latestBan] = bans;
		if (!latestBan) return;
		const issuedAt = banDateFormat.format(latestBan.banned_at * 1e3);
		const summary = bans.length === 1 ? Locale("ban.issued", issuedAt) : Locale("ban.multiple", bans.length, issuedAt);
		let expiresAt = 0;
		for (const ban of bans) {
			if (ban.expires_at === null) return `${summary}\n${Locale("ban.permanent")}`;
			expiresAt = Math.max(expiresAt, ban.expires_at);
		}
		return `${summary}\n${Locale("ban.expires", banDateFormat.format(expiresAt * 1e3))}`;
	}
	ban(duration = null, reason = null) {
		if (!db.run`
      WITH ban_times AS (
        SELECT unixepoch() AS banned_at, unixepoch('now', ${duration}) AS expires_at
      )
      INSERT INTO user_bans (user_id, reason, banned_at, expires_at)
      SELECT ${this.id}, ${reason}, banned_at, expires_at FROM ban_times
      WHERE ${duration} IS NULL OR expires_at > banned_at
    `.changes) throw new RangeError(`Ban duration for User<${this.id}> was invalid (received ${duration}).`);
		if (this.playerId) DropPlayer(this.playerId, this.formatBanMessage() ?? Locale("ban.notice"));
	}
	unban() {
		return db.run`
      UPDATE user_bans
      SET expires_at = unixepoch()
      WHERE user_id = ${this.id}
        AND (expires_at IS NULL OR expires_at > unixepoch())
    `.changes > 0;
	}
};
__decorate([Remote("id")], User.prototype, "id", void 0);
__decorate([Remote], User.prototype, "license", void 0);
__decorate([Remote], User.prototype, "set", null);
__decorate([Remote], User.prototype, "get", null);
__decorate([Remote], User.prototype, "isBanned", null);
__decorate([Remote], User.prototype, "getBans", null);
__decorate([Remote], User.prototype, "ban", null);
__decorate([Remote], User.prototype, "unban", null);
User.register();
// node_modules/.store/@overextended+oxmysql@2.14.3/node_modules/@overextended/oxmysql/MySQL.js
const QueryStore = [];
function assert(condition, message) {
	if (!condition) throw new TypeError(message);
}
const safeArgs = (query, params, cb, transaction) => {
	if (typeof query === "number") {
		query = QueryStore[query];
		assert(typeof query === "string", "First argument received invalid query store reference");
	}
	if (transaction) assert(typeof query === "object", `First argument expected object, recieved ${typeof query}`);
	else assert(typeof query === "string", `First argument expected string, received ${typeof query}`);
	if (params) {
		const paramType = typeof params;
		assert(paramType === "object" || paramType === "function", `Second argument expected object or function, received ${paramType}`);
		if (!cb && paramType === "function") {
			cb = params;
			params = void 0;
		}
	}
	if (cb !== void 0) assert(typeof cb === "function", `Third argument expected function, received ${typeof cb}`);
	return [
		query,
		params,
		cb
	];
};
const exp = global.exports.oxmysql;
const currentResourceName = GetCurrentResourceName();
function execute(method, query, params) {
	return new Promise((resolve, reject) => {
		exp[method](query, params, (result, error) => {
			if (error) return reject(error);
			resolve(result);
		}, currentResourceName, true);
	});
}
const oxmysql = {
	store(query) {
		assert(typeof query === "string", `Query expects a string, received ${typeof query}`);
		return QueryStore.push(query) - 1;
	},
	ready(callback) {
		setImmediate(async () => {
			while (GetResourceState("oxmysql") !== "started") await new Promise((resolve) => setTimeout(resolve, 50, null));
			callback();
		});
	},
	async query(query, params, cb) {
		[query, params, cb] = safeArgs(query, params, cb);
		const result = await execute("query", query, params);
		return cb ? cb(result) : result;
	},
	async single(query, params, cb) {
		[query, params, cb] = safeArgs(query, params, cb);
		const result = await execute("single", query, params);
		return cb ? cb(result) : result;
	},
	async scalar(query, params, cb) {
		[query, params, cb] = safeArgs(query, params, cb);
		const result = await execute("scalar", query, params);
		return cb ? cb(result) : result;
	},
	async update(query, params, cb) {
		[query, params, cb] = safeArgs(query, params, cb);
		const result = await execute("update", query, params);
		return cb ? cb(result) : result;
	},
	async insert(query, params, cb) {
		[query, params, cb] = safeArgs(query, params, cb);
		const result = await execute("insert", query, params);
		return cb ? cb(result) : result;
	},
	async prepare(query, params, cb) {
		[query, params, cb] = safeArgs(query, params, cb);
		const result = await execute("prepare", query, params);
		return cb ? cb(result) : result;
	},
	async rawExecute(query, params, cb) {
		[query, params, cb] = safeArgs(query, params, cb);
		const result = await execute("rawExecute", query, params);
		return cb ? cb(result) : result;
	},
	async transaction(query, params, cb) {
		[query, params, cb] = safeArgs(query, params, cb, true);
		const result = await execute("transaction", query, params);
		return cb ? cb(result) : result;
	},
	isReady() {
		return exp.isReady();
	},
	async awaitConnection() {
		return await exp.awaitConnection();
	},
	async startTransaction(cb) {
		return exp.startTransaction(cb, currentResourceName);
	}
};
// src/framework/common.ts
const frameworks = {
	es_extended: ["users", "identifier"],
	qbx_core: ["players", "citizenid"],
	"qb-core": ["players", "citizenid"],
	ox_core: ["characters", "charId"]
};
const framework = {
	name: Object.keys(frameworks).find((name) => {
		return GetResourceState(name) !== "missing";
	}),
	getDb(name) {
		return name ? frameworks[name] : [];
	}
};
// src/framework/server.ts
const [USER_TABLE, IDENTIFIER_COLUMN] = framework.getDb(framework.name);
const SELECT_UUID = `SELECT uuid FROM \`${USER_TABLE}\` WHERE \`${IDENTIFIER_COLUMN}\` = ? LIMIT 1`;
const UPDATE_UUID = `UPDATE \`${USER_TABLE}\` SET uuid = ? WHERE \`${IDENTIFIER_COLUMN}\` = ? AND (uuid IS NULL OR uuid = '')`;
oxmysql.ready(async () => {
	if (!USER_TABLE) return;
	if (await oxmysql.single(`SHOW COLUMNS FROM \`${USER_TABLE}\` WHERE Field = "uuid"`)) return;
	oxmysql.query(`ALTER TABLE \`${USER_TABLE}\` ADD COLUMN \`uuid\` CHAR(36) NULL UNIQUE`);
});
const setOffline = (playerId) => Character.setOffline(playerId);
on("ox:playerLoaded", (playerId, _userId, charId) => {
	Character.fromFramework(playerId, charId);
});
on("esx:playerLoaded", (playerId, player) => {
	Character.fromFramework(playerId, player.identifier);
});
on("QBCore:Server:PlayerLoaded", ({ PlayerData }) => {
	Character.fromFramework(PlayerData.source, PlayerData.citizenid);
});
on("ox:playerLogout", setOffline);
on("esx:playerLogout", setOffline);
on("QBCore:Server:OnPlayerUnload", setOffline);
// src/classes/character/server.ts
/**
* A persistent identity associated with a user. Multiple characters can exist for a single user.
*/
var Character = class Character extends RemoteClassProvider {
	static kvp = new KvpStore("character", "char_id");
	static online = /* @__PURE__ */ new Map();
	static fromId(charId) {
		if (!charId) throw new Error(`Invalid Character identifier '${charId}'.`);
		const cached = Character.getCached(charId);
		if (cached) return cached;
		const row = db.get`
      SELECT id, user_id, uuid_from_blob(uuid) AS uuid FROM character WHERE id = ${charId}
    `;
		if (!row) return;
		return Character.intern(row.id, () => new Character(row.id, row.user_id, row.uuid));
	}
	static setOnline(playerId, charId) {
		const user = User.getOnline(playerId) || User.setOnline(playerId);
		let id = typeof charId === "number" ? charId : void 0;
		if (typeof charId === "string") {
			id = db.get`SELECT id FROM character WHERE uuid = uuid_to_blob(${charId})`?.id;
			id ??= db.get`
        INSERT INTO character (user_id, uuid, last_seen) VALUES (${user.id}, uuid_to_blob(${charId}), unixepoch())
        RETURNING id
      `?.id;
			if (!id) throw new Error(`Failed to create a character for User<${user.id}>.`);
		} else if (charId === -1) id = db.get`
        SELECT id FROM character WHERE user_id = ${user.id} ORDER BY last_seen DESC LIMIT 1
      `?.id;
		if (!id) {
			Character.setOffline(playerId);
			return null;
		}
		const character = Character.fromId(id);
		if (character?.userId !== user.id) throw new Error(`User<${user.id}> does not own Character<${id}>.`);
		const previous = Character.online.get(playerId);
		if (previous === character) return character;
		if (previous) Character.setOffline(playerId);
		if (User.getOnline(playerId) !== user || Character.online.has(playerId)) return null;
		Character.online.set(playerId, character);
		const player = Player.fromId(playerId);
		player.sets("ox_uuid", character.uuid);
		player.setr("ox_char_id", character.id);
		emit("characterLoaded", playerId, user.id, character.id);
		return character;
	}
	static setOffline(playerId) {
		const character = Character.online.get(playerId);
		if (!character) return;
		Character.online.delete(playerId);
		if (DoesPlayerExist(playerId)) {
			const player = Player.fromId(playerId);
			player.sets("ox_uuid", null);
			player.sets("ox_char_id", null);
		}
		emit("characterUnloaded", playerId, character.userId, character.id);
	}
	static async fromFramework(playerId, identifier) {
		if (!framework.name) throw new Error(`Cannot load character, no framework adapter is available.`);
		await oxmysql.awaitConnection();
		let uuid$1 = await oxmysql.scalar(SELECT_UUID, [identifier]);
		if (!uuid$1) {
			const updated = await oxmysql.update(UPDATE_UUID, [uuid.generate(), identifier]);
			uuid$1 = await oxmysql.scalar(SELECT_UUID, [identifier]);
			if (updated && uuid$1);
		}
		if (!uuid$1) return;
		return Character.setOnline(playerId, uuid$1);
	}
	id;
	userId;
	uuid;
	constructor(id, userId, uuid) {
		super();
		this.id = id;
		this.userId = userId;
		this.uuid = uuid;
	}
	set(key, value) {
		return Character.kvp.set(this.id, key, value);
	}
	get(...keys) {
		return Character.kvp.get(this.id, ...keys);
	}
};
__decorate([Remote("id")], Character.prototype, "id", void 0);
__decorate([Remote], Character.prototype, "userId", void 0);
__decorate([Remote], Character.prototype, "uuid", void 0);
__decorate([Remote], Character.prototype, "set", null);
__decorate([Remote], Character.prototype, "get", null);
Character.register();
on("userSessionEnd", Character.setOffline);
if (!framework.name) on("userSessionStart", (playerId) => Character.setOnline(playerId, -1));
// src/session/server.ts
on("playerConnecting", async (playerName, _setKickReason, deferrals) => {
	const playerId = source;
	deferrals.defer();
	await sleep(0);
	let failureReason;
	try {
		const user = User.fromLicense(GetPlayerLicense(playerId));
		user.addTokens(getPlayerTokens(playerId));
		failureReason = user.formatBanMessage();
		if (user.playerId) DropPlayer(user.playerId, Locale("session.new_location"));
	} catch (error) {
		failureReason = Locale("session.verification_failed");
		console.error(Locale("session.verification_error", playerName, playerId));
		console.log(error);
	}
	if (failureReason) return deferrals.done(failureReason);
	deferrals.done();
});
on("playerJoining", async () => {
	const playerId = source;
	await sleep(2e4);
	if (await waitFor(() => {
		if (!DoesPlayerExist(playerId)) return false;
		if (GetPlayerPed(playerId)) return true;
	}, 1e3).catch(() => false)) User.setOnline(playerId);
});
on("playerDropped", () => User.setOffline(source));
setTimeout(() => {
	for (const id of getPlayers()) {
		const playerId = +id;
		if (User.getOnline(playerId)) continue;
		User.setOnline(playerId);
		if (framework.name) Character.setOnline(playerId, -1);
	}
}, 500);
// src/states/server/index.ts
on("onPlayerBucketChange", (playerId, bucket) => {
	Player.fromId(+playerId).setr("bucket", bucket);
});
on("onEntityBucketChange", (entityId, bucket) => {
	GameEntity.fromHandle(+entityId).setr("bucket", bucket);
});
export { cache as a, Player_exports as i, RemoteClassConsumer as n, RemoteClassProvider as r, Remote as t };
