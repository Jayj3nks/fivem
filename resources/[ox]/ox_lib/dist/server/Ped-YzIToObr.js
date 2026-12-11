import { a as __exportAll } from "./utils-FqvtmpKf.js";
import { t as GameEntity } from "./Entity-GACiRVmz.js";
// package/common/game/Ped/index.ts
var Ped_exports = /* @__PURE__ */ __exportAll({ Ped: () => Ped });
var Ped = class extends GameEntity {
	type = "Ped";
	/** Wraps an existing ped handle, or leaves the wrapper unbound for a zero handle. */
	constructor(handle) {
		super();
		if (!handle) return;
		this.setHandle(handle);
	}
	/** Returns the ped's current armour amount. */
	getArmour() {
		return GetPedArmour(this.handle);
	}
	/** Sets the ped's armour amount. */
	setArmour(amount) {
		SetPedArmour(this.handle, amount);
	}
};
export { Ped_exports as n, Ped as t };
