import "./utils-FqvtmpKf.js";
import { n as RemoteClassConsumer, r as RemoteClassProvider, t as Remote } from "./server.js";
// package/server/remote-class.ts
var User = class extends RemoteClassConsumer {
	static resource = "ox_lib";
};
var Character = class extends RemoteClassConsumer {
	static resource = "ox_lib";
};
export { Character, Remote, RemoteClassConsumer, RemoteClassProvider, User };
