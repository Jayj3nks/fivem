import { t as context } from "./utils-FqvtmpKf.js";
import { t as GameEntity } from "./Entity-GACiRVmz.js";
// package/common/game/Vehicle/index.ts
var Vehicle = class extends GameEntity {
	type = "Vehicle";
	/** Wraps an existing vehicle handle and its state bag. */
	constructor(handle) {
		super();
		this.setHandle(handle);
	}
	/** Returns the vehicle's category used by server vehicle creation. */
	getType() {
		return GetVehicleType(this.handle);
	}
	/** Returns the vehicle's number plate text. */
	getPlate() {
		return GetVehicleNumberPlateText(this.handle);
	}
	/** Sets the vehicle's number plate text. */
	setPlate(plate) {
		SetVehicleNumberPlateText(this.handle, plate);
	}
	/** Places the vehicle on the ground locally or requests placement through replicated state. */
	setOnGround() {
		if (context === "client") return SetVehicleOnGroundProperly(this.handle);
		return this.setr("ox_entity_setonground", true);
	}
};
export { Vehicle };
