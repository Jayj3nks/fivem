(function() {
	var __commonJSMin = (cb, mod) => () => (mod || (cb((mod = { exports: {} }).exports, mod, mod.exports), cb = null), mod.exports);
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
	(/* @__PURE__ */ __commonJSMin(((exports) => {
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
	Object.keys({
		es_extended: ["users", "identifier"],
		qbx_core: ["players", "citizenid"],
		"qb-core": ["players", "citizenid"],
		ox_core: ["characters", "charId"]
	}).find((name) => {
		return GetResourceState(name) !== "missing";
	});
})();
