import { r as waitFor } from "./utils-FqvtmpKf.js";
// package/client/streaming/index.ts
/** Requests an asset and returns it once loaded, rejecting after the timeout in milliseconds. */
function streamingRequest(request, hasLoaded, assetType, asset, timeout = 3e4, ...args) {
	if (hasLoaded(asset)) return asset;
	request(asset, ...args);
	return waitFor(() => {
		if (hasLoaded(asset)) return asset;
	}, timeout).catch((err) => {
		throw new Error(`failed to load ${assetType} '${asset}' - ${err}.`);
	});
}
/** Loads a model by name or hash, throwing for invalid models and rejecting on timeout. */
const requestModel = (model, timeout) => {
	if (typeof model !== "number") model = GetHashKey(model);
	if (!IsModelValid(model)) throw new Error(`attempted to load invalid model '${model}'`);
	return streamingRequest(RequestModel, HasModelLoaded, "model", model, timeout);
};
export { requestModel };
