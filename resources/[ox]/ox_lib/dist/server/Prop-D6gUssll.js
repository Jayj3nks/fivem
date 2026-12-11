import { t as context } from "./utils-FqvtmpKf.js";
import { t as GameEntity } from "./Entity-GACiRVmz.js";
// package/common/game/Prop/index.ts
var Prop = class extends GameEntity {
	type = "Prop";
	/** Wraps an existing object handle and its state bag. */
	constructor(handle) {
		super();
		this.setHandle(handle);
	}
	/** Places the object on the ground locally or requests placement through replicated state. */
	setOnGround() {
		if (context === "client") return PlaceObjectOnGroundProperly(this.handle);
		return this.setr("ox_entity_setonground", true);
	}
};
export { Prop };
