import { t as context } from "./utils-FqvtmpKf.js";
// package/common/math.ts
/**
* Clamps a number between a minimum and maximum value.
*
* @param value The number to clamp.
* @param min The minimum value.
* @param max The maximum value.
* @returns The clamped number.
*/
function clamp(value, min, max) {
	return Math.max(min, Math.min(max, value));
}
// package/common/vector.ts
/**
* A base vector class inherited by all vector classes.
*/
var Vector = class Vector {
	static size;
	static keys;
	/**
	* Validates the component types supplied by a concrete vector constructor.
	*
	* @param x - The x-component of the vector.
	* @param y - The y-component of the vector.
	* @param z - The z-component of the vector (optional).
	* @param w - The w-component of the vector (optional).
	*/
	constructor(...args) {
		for (let i = 0; i < this.size; i++) if (typeof args[i] !== "number") throw new TypeError(`${this.constructor.name} argument at index ${i} must be a number, but got ${typeof args[i]}`);
	}
	/** Returns the number of components in this vector class. */
	get size() {
		return this.constructor.size;
	}
	/**
	* Creates a vector from binary data in a MsgpackBuffer.
	* @param msgpackBuffer The buffer containing binary data.
	* @returns A new vector instance.
	*/
	static fromBuffer({ buffer, type }) {
		if (type < 20 || type > 22) throw new Error("Buffer type is not a valid Vector.");
		const length = buffer.length / 4;
		const arr = new Float32Array(buffer.buffer, buffer.byteOffset, length);
		return this.fromArray(arr);
	}
	/**
	* Creates a vector from an array of numbers.
	*
	* @param primitive - An array representing the components of a vector.
	* @returns A new instance of the receiving vector class.
	*/
	static fromArray(primitive) {
		const [x, y, z, w] = primitive;
		return new this(x, y, z, w);
	}
	/**
	* Creates a vector from a string, number, array, or object.
	*
	* @param primitive - A string, number, array, or object with vector-like components.
	* @returns A new vector instance corresponding to the input.
	*/
	static fromInput(primitive) {
		switch (typeof primitive) {
			case "string":
				const matches = primitive.match(/(?<![a-zA-Z0-9_])-?\d+(?:\.\d+)?/g);
				if (!matches || matches.length > 4) break;
				return this.fromArray(matches.map(Number));
			case "number": return new this(primitive, primitive, primitive, primitive);
			case "object":
				if (Array.isArray(primitive)) return this.fromArray(primitive);
				if ("buffer" in primitive) return this.fromBuffer(primitive);
				const { x, y, z, w } = primitive;
				return new this(x, y, z, w);
		}
		throw new Error(`Could not parse value into vector components (received ${JSON.stringify(primitive)}).`);
	}
	/**
	* Converts a list of component arrays into an array of vector instances.
	*
	* @param primitives - An array of number arrays representing multiple vectors.
	* @returns An array of vector instances.
	*/
	static fromArrays(primitives) {
		return primitives.map(this.fromArray, this);
	}
	/**
	* Applies a mathematical operation to each component of the vector.
	*
	* @param v The other vector or scalar to operate with.
	* @param operator - A function that defines the operation to apply.
	* @returns A reference to the vector.
	*/
	operate(v, operator) {
		const vec = this.constructor === v.constructor ? v : this.constructor.fromInput(v);
		this.x = operator(this.x, vec.x);
		this.y = operator(this.y, vec.y);
		if (this.size > 2) this.z = operator(this.z, vec.z);
		if (this.size > 3) this.w = operator(this.w, vec.w);
		return this;
	}
	/**
	* Adds the components of the vector by the components of another vector or scalar value.
	* @param v The target vector or scalar value.
	* @returns A reference to the vector.
	*/
	add(v) {
		return this.operate(v, (x, y) => x + y);
	}
	/**
	* Subtracts the components of the vector by the components of another vector or scalar value.
	* @param v The target vector or scalar value.
	* @returns A reference to the vector.
	*/
	subtract(v) {
		return this.operate(v, (x, y) => x - y);
	}
	/**
	* Multiplies the components of the vector by the components of another vector or scalar value.
	* @param v The target vector or scalar value.
	* @returns A reference to the vector.
	*/
	multiply(v) {
		return this.operate(v, (x, y) => x * y);
	}
	/**
	* Divides the components of the vector by the components of another vector or scalar value.
	* @param v The target vector or scalar vector.
	* @returns A reference to the vector.
	*/
	divide(v) {
		return this.operate(v, (x, y) => x / y);
	}
	/**
	* Linearly interpolates each component of the vector towards another vector or scalar value.
	* @param v The target vector or scalar value.
	* @param factor The interpolation factor, typically between 0 and 1.
	* @returns A reference to the vector.
	*/
	lerp(v, factor) {
		return this.operate(v, (a, b) => a + (b - a) * factor);
	}
	/**
	* Computes the dot product of this vector and another.
	*
	* @param v The vector to perform the dot product with.
	* @returns The scalar dot product value.
	*/
	dot(v) {
		const vec = v instanceof Vector ? v : this.constructor.fromInput(v);
		if (this.size !== vec.size) throw new Error("Vectors must have the same dimensions.");
		return this.x * vec.x + this.y * vec.y + (this.size > 2 ? this.z * vec.z : 0) + (this.size > 3 ? this.w * vec.w : 0);
	}
	/**
	* Returns a normalized copy of this vector with magnitude 1.
	*
	* @returns A normalized vector.
	*/
	normalize() {
		return this.clone().divide(this.length());
	}
	/**
	* Calculates the squared Euclidean length (magnitude) of this vector.
	*
	* @returns The magnitude of the vector.
	*/
	lengthSquared() {
		return this.x * this.x + this.y * this.y + (this.size > 2 ? this.z * this.z : 0) + (this.size > 3 ? this.w * this.w : 0);
	}
	/**
	* Calculates the Euclidean length (magnitude) of this vector.
	*
	* @returns The magnitude of the vector.
	*/
	length() {
		return Math.hypot(this.x, this.y, this.z ?? 0, this.w ?? 0);
	}
	/** Visits each component in x, y, z, w order with its key and index. */
	forEach(callback) {
		const keys = this.constructor.keys;
		for (let i = 0; i < keys.length; i++) {
			const key = keys[i];
			callback(this[key], key, i);
		}
	}
	/**
	* Returns a string representation of the vector, such as "vector3(1, 2, 3)".
	*/
	toString() {
		return `vector${this.size}(${this.toArray().join(", ")})`;
	}
	/**
	* Creates a new vector with the same component values as this one.
	*
	* @returns A cloned vector.
	*/
	clone() {
		return this.constructor.fromInput(this);
	}
	/**
	* Computes the squared Euclidean distance to another vector.
	*
	* @param v The vector to compute distance to.
	* @returns The squared distance.
	*/
	distanceSquared(v) {
		const vec = v instanceof Vector ? v : this.constructor.fromInput(v);
		return (this.x - vec.x) ** 2 + (this.y - vec.y) ** 2 + (this.size > 2 ? (this.z - vec.z) ** 2 : 0) + (this.size > 3 ? (this.w - vec.w) ** 2 : 0);
	}
	/**
	* Computes the Euclidean distance to another vector.
	*
	* @param v The vector to compute distance to.
	* @returns The distance.
	*/
	distance(v) {
		return Math.hypot(this.x - v.x, this.y - v.y, this.size > 2 ? this.z - v.z : 0, this.size > 3 ? this.w - v.w : 0);
	}
	/**
	* Converts the vector to an array of component values.
	*
	* @returns An array representing the vector.
	*/
	toArray() {
		return [...this];
	}
	/**
	* Replaces the current vector's components with another vector's values.
	*
	* @param v The vector to copy components from.
	* @returns A reference to the vector.
	*/
	copy(v) {
		return this.operate(v, (_, y) => y);
	}
	/**
	* Creates a new vector by reordering or duplicating components using a swizzle string.
	*
	* @param components - A string like 'xy', 'zyx', or 'wzyx' specifying the desired component order.
	* @returns A new vector based on the swizzle pattern.
	*/
	swizzle(components) {
		if (!/^[xyzw]+$/.test(components)) throw new Error(`Invalid key in swizzle components (${components}).`);
		const arr = components.split("").map((char) => this[char] ?? 0);
		const vector = arr.length === 2 ? Vector2 : arr.length === 3 ? Vector3 : arr.length === 4 ? Vector4 : null;
		if (!vector) throw new Error(`Invalid vector length (received ${arr.length} components)`);
		return vector.fromArray(arr);
	}
	/**
	* Compares this vector to another for exact component equality.
	*
	* @param v The vector to compare with.
	* @returns `true` if all components are equal, otherwise `false`.
	*/
	equals(v) {
		if (this.size !== v.size) return false;
		const keys = this.constructor.keys;
		for (const key of keys) if (this[key] !== v[key]) return false;
		return true;
	}
	/**
	* Clamps a vector's components between the corresponding components of `min` and `max`.
	* @param min A scalar or vector defining the minimum value for each component.
	* @param max A scalar or vector defining the maximum value for each component.
	* @returns A reference to the vector.
	*/
	clamp(min, max) {
		const minVec = typeof min === "number" || min instanceof Vector ? min : this.constructor.fromInput(min);
		const maxVec = typeof max === "number" || max instanceof Vector ? max : this.constructor.fromInput(max);
		const minIsNumber = typeof min === "number";
		const maxIsNumber = typeof max === "number";
		this.forEach((value, key) => {
			const minValue = minIsNumber ? min : minVec[key];
			const maxValue = maxIsNumber ? max : maxVec[key];
			this[key] = clamp(value, minValue, maxValue);
		});
		return this;
	}
	/**
	* Rounds the components of the vector up to the nearest integer.
	* @returns A reference to the vector.
	*/
	ceil() {
		return this.operate(this, (x) => Math.ceil(x));
	}
	/**
	* Rounds the components of the vector down to the nearest integer.
	* @returns A reference to the vector.
	*/
	floor() {
		return this.operate(this, (x) => Math.floor(x));
	}
	/**
	* Rounds the components of the vector to the nearest integer.
	* @returns A reference to the vector.
	*/
	round() {
		return this.operate(this, (x) => Math.round(x));
	}
};
/**
* Represents a 2-dimensional vector.
*/
var Vector2 = class Vector2 extends Vector {
	static size = 2;
	static keys = ["x", "y"];
	/**
	* Constructs a new 2D vector.
	* @param x The x-component of the vector.
	* @param y The y-component of the vector.
	*/
	constructor(x = 0, y = 0) {
		super(x, y);
		this.x = x;
		this.y = y;
	}
	/** Iterates over this vector's components in declaration order. */
	*[Symbol.iterator]() {
		yield this.x;
		yield this.y;
	}
	/**
	* Computes the cross product between this and another vector.
	*
	* @param v The other vector.
	* @returns The signed scalar cross product.
	*/
	cross(v) {
		const vec = v instanceof Vector ? v : Vector2.fromInput(v);
		return this.x * vec.y - this.y * vec.x;
	}
};
/**
* Represents a 3-dimensional vector.
*/
var Vector3 = class Vector3 extends Vector {
	static size = 3;
	static keys = [
		"x",
		"y",
		"z"
	];
	z = 0;
	/**
	* Constructs a new 3D vector.
	* @param x The x-component of the vector.
	* @param y The y-component of the vector.
	* @param z The z-component of the vector.
	*/
	constructor(x = 0, y = 0, z = 0) {
		super(x, y, z);
		this.x = x;
		this.y = y;
		this.z = z;
	}
	/** Iterates over this vector's components in declaration order. */
	*[Symbol.iterator]() {
		yield this.x;
		yield this.y;
		yield this.z;
	}
	/**
	* Computes the cross product between this and another vector.
	*
	* @param v The other vector.
	* @returns A new vector orthogonal to both inputs.
	*/
	cross(v) {
		const vec = v instanceof Vector3 ? v : Vector3.fromInput(v);
		return new Vector3(this.y * vec.z - this.z * vec.y, this.z * vec.x - this.x * vec.z, this.x * vec.y - this.y * vec.x);
	}
};
/**
* Represents a 4-dimensional vector.
*/
var Vector4 = class extends Vector {
	static size = 4;
	static keys = [
		"x",
		"y",
		"z",
		"w"
	];
	z = 0;
	w = 0;
	/**
	* Constructs a new 4D vector.
	* @param x The x-component of the vector.
	* @param y The y-component of the vector.
	* @param z The z-component of the vector.
	* @param w The w-component of the vector.
	*/
	constructor(x = 0, y = 0, z = 0, w = 0) {
		super(x, y, z, w);
		this.x = x;
		this.y = y;
		this.z = z;
		this.w = w;
	}
	/** Iterates over this vector's components in declaration order. */
	*[Symbol.iterator]() {
		yield this.x;
		yield this.y;
		yield this.z;
		yield this.w;
	}
};
// package/common/uuid/index.ts
let state = (Date.now() ^ Math.random() * 4294967295) >>> 0;
function byte() {
	state ^= state << 13;
	state ^= state >>> 17;
	state ^= state << 5;
	return state >>> 0 & 255;
}
const hex = (n) => n.toString(16).padStart(2, "0");
const uuid = {
	/** Generates a UUID v7 string. */
	generate() {
		const timestamp = Date.now();
		const bytes = Array(16);
		for (let i = 0; i < 6; i++) bytes[i] = Math.floor(timestamp / 2 ** (40 - i * 8)) & 255;
		for (let i = 6; i < 16; i++) bytes[i] = byte();
		bytes[6] = bytes[6] & 15 | 112;
		bytes[8] = bytes[8] & 63 | 128;
		return bytes.map(hex).join("").replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, "$1-$2-$3-$4-$5");
	},
	/** Checks if a string is a valid UUID v7. */
	validate(str) {
		if (typeof str !== "string" || str.length !== 36) return false;
		if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(str)) return false;
		const version = parseInt(str[14], 16);
		const variant = parseInt(str[19], 16);
		return version === 7 && (variant & 12) === 8;
	}
};
// package/common/game/Entity/index.ts
const isServer = context === "server";
const allowStateBagReplication = isServer || !GetConvarBool("sv_stateBagStrictMode", false);
const instancesByClass = /* @__PURE__ */ new WeakMap();
const instanceRegistry = new FinalizationRegistry(({ instances, key, ref }) => {
	if (instances.get(key) === ref) instances.delete(key);
});
let Ped;
let Player;
let Prop;
let Vehicle;
(async () => {
	[{Ped}, {Player}, {Prop}, {Vehicle}] = await Promise.all([
		import("./Ped-YzIToObr.js").then((n) => n.n),
		import("./server.js").then((n) => n.i),
		import("./Prop-D6gUssll.js"),
		import("./Vehicle-FMVzv27m.js")
	]);
})();
var GameEntity = class GameEntity {
	#handle = 0;
	#identity;
	type = "";
	/** The entity's network id. */
	netId = 0;
	statebag = "";
	/**
	* Gets or creates a wrapper by handle. `Player` looks up the ped's server ID.
	* @throws If the handle passed to `Player.fromHandle` is invalid or belongs to a non-player ped.
	*/
	static fromHandle(handle) {
		if ("fromId" in this) {
			if (!IsPedAPlayer(handle)) throw new Error(`Entity handle ${handle} does not identify a player ped.`);
			const serverId = isServer ? NetworkGetEntityOwner(handle) : GetPlayerServerId(NetworkGetPlayerIndexFromPed(handle));
			return this.fromId(serverId);
		}
		if (this === GameEntity) switch (GetEntityType(handle)) {
			case 1: return Ped.fromHandle(handle);
			case 2: return Vehicle.fromHandle(handle);
			case 3: return Prop.fromHandle(handle);
		}
		const instances = this.getCache();
		const cached = instances.get(handle)?.deref();
		if (cached?.isValid()) return cached;
		instances.delete(handle);
		const entity = new this(handle);
		this.cacheInstance(handle, entity);
		return entity;
	}
	/** Gets or creates the class's weak cache. */
	static getCache() {
		let instances = instancesByClass.get(this);
		if (!instances) {
			instances = /* @__PURE__ */ new Map();
			instancesByClass.set(this, instances);
		}
		return instances;
	}
	/** Caches an instance by handle or player server ID. */
	static cacheInstance(key, entity) {
		const ref = new WeakRef(entity);
		const instances = this.getCache();
		instances.set(key, ref);
		instanceRegistry.register(entity, {
			instances,
			key,
			ref
		});
	}
	/** Writes entity state, requesting server validation for synced values and strict client replication. */
	async set(key, value, mode) {
		if (mode && !this.netId) mode = void 0;
		if (mode === 1 && !allowStateBagReplication || mode === 2) {
			if (mode === 2 && this.type !== "Player") throw new Error("Setting synced-states is not supported for non-player entities.");
			if (!isServer) return await import("./callback-BKMwKhwR.js").then((m) => m.triggerServerCallback("ox_lib:requestSetStateBag", null, this.statebag, key, value, mode)) ? this.set(key, value) : false;
			emitNet("ox_lib:setStateBagValue", this.netId, key, value);
		}
		const packed = msgpack_pack(value);
		SetStateBagValue(this.statebag, key, packed, packed.length, mode === 1);
		return true;
	}
	/** Writes replicated entity state, requesting server validation for clients in strict mode. */
	async setr(key, value) {
		return this.set(key, value, 1);
	}
	/** Writes a synced value to the entity's state. Client-set values are validated by the server. */
	async sets(key, value) {
		return this.set(key, value, 2);
	}
	/** Returns a value from the entity's state. */
	get(key) {
		return GetStateBagValue(this.statebag, key);
	}
	/** Returns if a key exists in the entity's state. */
	has(key) {
		return !!StateBagHasKey(this.statebag, key);
	}
	/** Returns an array of all keys in the entity's state. */
	keys() {
		return GetStateBagKeys(this.statebag);
	}
	/** The entity's script handle */
	get handle() {
		return this.#handle;
	}
	/** Updates the script handle, network id, and state bag used by this wrapper. */
	setHandle(handle) {
		this.#handle = handle;
		if (this.type === "Player") {
			this.statebag = `player:${this.netId}`;
			this.#identity = this.get("ox_user_id");
			return;
		}
		this.netId = NetworkGetNetworkIdFromEntity(handle);
		this.statebag = this.netId ? `entity:${this.netId}` : `localEntity:${handle}`;
		if (!this.netId || isServer) EnsureEntityStateBag(handle);
		let identity = this.get("ox_entity_identity");
		if (!identity) {
			identity = uuid.generate();
			this.set("ox_entity_identity", identity);
		}
		this.#identity = identity;
	}
	/** Returns whether the original bound entity still exists at this handle. */
	isValid() {
		const handle = this.handle;
		if (!handle || !DoesEntityExist(handle)) return false;
		const isPlayer = this.type === "Player";
		if (!isPlayer) {
			if ((isServer || NetworkGetEntityIsNetworked(handle) ? NetworkGetNetworkIdFromEntity(handle) : 0) !== this.netId) return false;
		}
		return this.get(isPlayer ? "ox_user_id" : "ox_entity_identity") === this.#identity;
	}
	/** Returns the entity's world coordinates. */
	getCoords() {
		return Vector3.fromArray(GetEntityCoords(this.handle));
	}
	/** Moves the entity to world coordinates with the supplied placement flags. */
	setCoords(x, y, z, deadFlag = false, ragdollFlag = false, clearArea = false) {
		SetEntityCoords(this.handle, x, y, z, true, deadFlag, ragdollFlag, clearArea);
	}
	/** Returns the entity's model hash. */
	getModel() {
		return GetEntityModel(this.handle);
	}
	/** Returns the entity's heading in degrees. */
	getHeading() {
		return GetEntityHeading(this.handle);
	}
	/** Sets the entity's heading in degrees. */
	setHeading(heading) {
		SetEntityHeading(this.handle, heading);
	}
	/** Returns the server routing bucket or its client state bag value, defaulting to zero. */
	getRoutingBucket() {
		return isServer ? GetEntityRoutingBucket(this.handle) : this.get("bucket") ?? 0;
	}
	/** Sets and replicates the entity's routing bucket on the server. */
	setRoutingBucket(bucket) {
		if (!isServer) return;
		SetEntityRoutingBucket(this.handle, bucket);
	}
};
export { uuid as n, GameEntity as t };
