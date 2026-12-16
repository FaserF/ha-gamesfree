// node_modules/@lit/reactive-element/css-tag.js
var e = globalThis, t = e.ShadowRoot && (e.ShadyCSS === void 0 || e.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, n = Symbol(), r = /* @__PURE__ */ new WeakMap(), i = class {
	constructor(e, t, r) {
		if (this._$cssResult$ = !0, r !== n) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
		this.cssText = e, this.t = t;
	}
	get styleSheet() {
		let e = this.o, n = this.t;
		if (t && e === void 0) {
			let t = n !== void 0 && n.length === 1;
			t && (e = r.get(n)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), t && r.set(n, e));
		}
		return e;
	}
	toString() {
		return this.cssText;
	}
}, a = (e) => new i(typeof e == "string" ? e : e + "", void 0, n), o = (e, ...t) => new i(e.length === 1 ? e[0] : t.reduce((t, n, r) => t + ((e) => {
	if (!0 === e._$cssResult$) return e.cssText;
	if (typeof e == "number") return e;
	throw Error("Value passed to 'css' function must be a 'css' function result: " + e + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
})(n) + e[r + 1], e[0]), e, n), s = (n, r) => {
	if (t) n.adoptedStyleSheets = r.map((e) => e instanceof CSSStyleSheet ? e : e.styleSheet);
	else for (let t of r) {
		let r = document.createElement("style"), i = e.litNonce;
		i !== void 0 && r.setAttribute("nonce", i), r.textContent = t.cssText, n.appendChild(r);
	}
}, c = t ? (e) => e : (e) => e instanceof CSSStyleSheet ? ((e) => {
	let t = "";
	for (let n of e.cssRules) t += n.cssText;
	return a(t);
})(e) : e, { is: l, defineProperty: u, getOwnPropertyDescriptor: d, getOwnPropertyNames: ee, getOwnPropertySymbols: te, getPrototypeOf: ne } = Object, f = globalThis, re = f.trustedTypes, ie = re ? re.emptyScript : "", ae = f.reactiveElementPolyfillSupport, p = (e, t) => e, m = {
	toAttribute(e, t) {
		switch (t) {
			case Boolean:
				e = e ? ie : null;
				break;
			case Object:
			case Array: e = e == null ? e : JSON.stringify(e);
		}
		return e;
	},
	fromAttribute(e, t) {
		let n = e;
		switch (t) {
			case Boolean:
				n = e !== null;
				break;
			case Number:
				n = e === null ? null : Number(e);
				break;
			case Object:
			case Array: try {
				n = JSON.parse(e);
			} catch {
				n = null;
			}
		}
		return n;
	}
}, h = (e, t) => !l(e, t), oe = {
	attribute: !0,
	type: String,
	converter: m,
	reflect: !1,
	useDefault: !1,
	hasChanged: h
};
Symbol.metadata ??= Symbol("metadata"), f.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var g = class extends HTMLElement {
	static addInitializer(e) {
		this._$Ei(), (this.l ??= []).push(e);
	}
	static get observedAttributes() {
		return this.finalize(), this._$Eh && [...this._$Eh.keys()];
	}
	static createProperty(e, t = oe) {
		if (t.state && (t.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((t = Object.create(t)).wrapped = !0), this.elementProperties.set(e, t), !t.noAccessor) {
			let n = Symbol(), r = this.getPropertyDescriptor(e, n, t);
			r !== void 0 && u(this.prototype, e, r);
		}
	}
	static getPropertyDescriptor(e, t, n) {
		let { get: r, set: i } = d(this.prototype, e) ?? {
			get() {
				return this[t];
			},
			set(e) {
				this[t] = e;
			}
		};
		return {
			get: r,
			set(t) {
				let a = r?.call(this);
				i?.call(this, t), this.requestUpdate(e, a, n);
			},
			configurable: !0,
			enumerable: !0
		};
	}
	static getPropertyOptions(e) {
		return this.elementProperties.get(e) ?? oe;
	}
	static _$Ei() {
		if (this.hasOwnProperty(p("elementProperties"))) return;
		let e = ne(this);
		e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
	}
	static finalize() {
		if (this.hasOwnProperty(p("finalized"))) return;
		if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(p("properties"))) {
			let e = this.properties, t = [...ee(e), ...te(e)];
			for (let n of t) this.createProperty(n, e[n]);
		}
		let e = this[Symbol.metadata];
		if (e !== null) {
			let t = litPropertyMetadata.get(e);
			if (t !== void 0) for (let [e, n] of t) this.elementProperties.set(e, n);
		}
		this._$Eh = /* @__PURE__ */ new Map();
		for (let [e, t] of this.elementProperties) {
			let n = this._$Eu(e, t);
			n !== void 0 && this._$Eh.set(n, e);
		}
		this.elementStyles = this.finalizeStyles(this.styles);
	}
	static finalizeStyles(e) {
		let t = [];
		if (Array.isArray(e)) {
			let n = new Set(e.flat(1 / 0).reverse());
			for (let e of n) t.unshift(c(e));
		} else e !== void 0 && t.push(c(e));
		return t;
	}
	static _$Eu(e, t) {
		let n = t.attribute;
		return !1 === n ? void 0 : typeof n == "string" ? n : typeof e == "string" ? e.toLowerCase() : void 0;
	}
	constructor() {
		super(), this._$Ep = void 0, this.isUpdatePending = !1, this.hasUpdated = !1, this._$Em = null, this._$Ev();
	}
	_$Ev() {
		this._$ES = new Promise((e) => this.enableUpdating = e), this._$AL = /* @__PURE__ */ new Map(), this._$E_(), this.requestUpdate(), this.constructor.l?.forEach((e) => e(this));
	}
	addController(e) {
		(this._$EO ??= /* @__PURE__ */ new Set()).add(e), this.renderRoot !== void 0 && this.isConnected && e.hostConnected?.();
	}
	removeController(e) {
		this._$EO?.delete(e);
	}
	_$E_() {
		let e = /* @__PURE__ */ new Map(), t = this.constructor.elementProperties;
		for (let n of t.keys()) this.hasOwnProperty(n) && (e.set(n, this[n]), delete this[n]);
		e.size > 0 && (this._$Ep = e);
	}
	createRenderRoot() {
		let e = this.shadowRoot ?? this.attachShadow(this.constructor.shadowRootOptions);
		return s(e, this.constructor.elementStyles), e;
	}
	connectedCallback() {
		this.renderRoot ??= this.createRenderRoot(), this.enableUpdating(!0), this._$EO?.forEach((e) => e.hostConnected?.());
	}
	enableUpdating(e) {}
	disconnectedCallback() {
		this._$EO?.forEach((e) => e.hostDisconnected?.());
	}
	attributeChangedCallback(e, t, n) {
		this._$AK(e, n);
	}
	_$ET(e, t) {
		let n = this.constructor.elementProperties.get(e), r = this.constructor._$Eu(e, n);
		if (r !== void 0 && !0 === n.reflect) {
			let i = (n.converter?.toAttribute === void 0 ? m : n.converter).toAttribute(t, n.type);
			this._$Em = e, i == null ? this.removeAttribute(r) : this.setAttribute(r, i), this._$Em = null;
		}
	}
	_$AK(e, t) {
		let n = this.constructor, r = n._$Eh.get(e);
		if (r !== void 0 && this._$Em !== r) {
			let e = n.getPropertyOptions(r), i = typeof e.converter == "function" ? { fromAttribute: e.converter } : e.converter?.fromAttribute === void 0 ? m : e.converter;
			this._$Em = r;
			let a = i.fromAttribute(t, e.type);
			this[r] = a ?? this._$Ej?.get(r) ?? a, this._$Em = null;
		}
	}
	requestUpdate(e, t, n, r = !1, i) {
		if (e !== void 0) {
			let a = this.constructor;
			if (!1 === r && (i = this[e]), n ??= a.getPropertyOptions(e), !((n.hasChanged ?? h)(i, t) || n.useDefault && n.reflect && i === this._$Ej?.get(e) && !this.hasAttribute(a._$Eu(e, n)))) return;
			this.C(e, t, n);
		}
		!1 === this.isUpdatePending && (this._$ES = this._$EP());
	}
	C(e, t, { useDefault: n, reflect: r, wrapped: i }, a) {
		n && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(e) && (this._$Ej.set(e, a ?? t ?? this[e]), !0 !== i || a !== void 0) || (this._$AL.has(e) || (this.hasUpdated || n || (t = void 0), this._$AL.set(e, t)), !0 === r && this._$Em !== e && (this._$Eq ??= /* @__PURE__ */ new Set()).add(e));
	}
	async _$EP() {
		this.isUpdatePending = !0;
		try {
			await this._$ES;
		} catch (e) {
			Promise.reject(e);
		}
		let e = this.scheduleUpdate();
		return e != null && await e, !this.isUpdatePending;
	}
	scheduleUpdate() {
		return this.performUpdate();
	}
	performUpdate() {
		if (!this.isUpdatePending) return;
		if (!this.hasUpdated) {
			if (this.renderRoot ??= this.createRenderRoot(), this._$Ep) {
				for (let [e, t] of this._$Ep) this[e] = t;
				this._$Ep = void 0;
			}
			let e = this.constructor.elementProperties;
			if (e.size > 0) for (let [t, n] of e) {
				let { wrapped: e } = n, r = this[t];
				!0 !== e || this._$AL.has(t) || r === void 0 || this.C(t, void 0, n, r);
			}
		}
		let e = !1, t = this._$AL;
		try {
			e = this.shouldUpdate(t), e ? (this.willUpdate(t), this._$EO?.forEach((e) => e.hostUpdate?.()), this.update(t)) : this._$EM();
		} catch (t) {
			throw e = !1, this._$EM(), t;
		}
		e && this._$AE(t);
	}
	willUpdate(e) {}
	_$AE(e) {
		this._$EO?.forEach((e) => e.hostUpdated?.()), this.hasUpdated || (this.hasUpdated = !0, this.firstUpdated(e)), this.updated(e);
	}
	_$EM() {
		this._$AL = /* @__PURE__ */ new Map(), this.isUpdatePending = !1;
	}
	get updateComplete() {
		return this.getUpdateComplete();
	}
	getUpdateComplete() {
		return this._$ES;
	}
	shouldUpdate(e) {
		return !0;
	}
	update(e) {
		this._$Eq &&= this._$Eq.forEach((e) => this._$ET(e, this[e])), this._$EM();
	}
	updated(e) {}
	firstUpdated(e) {}
};
g.elementStyles = [], g.shadowRootOptions = { mode: "open" }, g[p("elementProperties")] = /* @__PURE__ */ new Map(), g[p("finalized")] = /* @__PURE__ */ new Map(), ae?.({ ReactiveElement: g }), (f.reactiveElementVersions ??= []).push("2.1.2");
// node_modules/lit-html/lit-html.js
var _ = globalThis, v = (e) => e, y = _.trustedTypes, b = y ? y.createPolicy("lit-html", { createHTML: (e) => e }) : void 0, x = "$lit$", S = `lit$${Math.random().toFixed(9).slice(2)}$`, se = "?" + S, ce = `<${se}>`, C = document, w = () => C.createComment(""), T = (e) => e === null || typeof e != "object" && typeof e != "function", E = Array.isArray, le = (e) => E(e) || typeof e?.[Symbol.iterator] == "function", D = "[ 	\n\f\r]", O = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, ue = /-->/g, k = />/g, A = RegExp(`>|${D}(?:([^\\s"'>=/]+)(${D}*=${D}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), j = /'/g, de = /"/g, fe = /^(?:script|style|textarea|title)$/i, M = ((e) => (t, ...n) => ({
	_$litType$: e,
	strings: t,
	values: n
}))(1), N = Symbol.for("lit-noChange"), P = Symbol.for("lit-nothing"), pe = /* @__PURE__ */ new WeakMap(), F = C.createTreeWalker(C, 129);
function me(e, t) {
	if (!E(e) || !e.hasOwnProperty("raw")) throw Error("invalid template strings array");
	return b === void 0 ? t : b.createHTML(t);
}
var he = (e, t) => {
	let n = e.length - 1, r = [], i, a = t === 2 ? "<svg>" : t === 3 ? "<math>" : "", o = O;
	for (let t = 0; t < n; t++) {
		let n = e[t], s, c, l = -1, u = 0;
		for (; u < n.length && (o.lastIndex = u, c = o.exec(n), c !== null);) u = o.lastIndex, o === O ? c[1] === "!--" ? o = ue : c[1] === void 0 ? c[2] === void 0 ? c[3] !== void 0 && (o = A) : (fe.test(c[2]) && (i = RegExp("</" + c[2], "g")), o = A) : o = k : o === A ? c[0] === ">" ? (o = i ?? O, l = -1) : c[1] === void 0 ? l = -2 : (l = o.lastIndex - c[2].length, s = c[1], o = c[3] === void 0 ? A : c[3] === "\"" ? de : j) : o === de || o === j ? o = A : o === ue || o === k ? o = O : (o = A, i = void 0);
		let d = o === A && e[t + 1].startsWith("/>") ? " " : "";
		a += o === O ? n + ce : l >= 0 ? (r.push(s), n.slice(0, l) + x + n.slice(l) + S + d) : n + S + (l === -2 ? t : d);
	}
	return [me(e, a + (e[n] || "<?>") + (t === 2 ? "</svg>" : t === 3 ? "</math>" : "")), r];
}, I = class e {
	constructor({ strings: t, _$litType$: n }, r) {
		let i;
		this.parts = [];
		let a = 0, o = 0, s = t.length - 1, c = this.parts, [l, u] = he(t, n);
		if (this.el = e.createElement(l, r), F.currentNode = this.el.content, n === 2 || n === 3) {
			let e = this.el.content.firstChild;
			e.replaceWith(...e.childNodes);
		}
		for (; (i = F.nextNode()) !== null && c.length < s;) {
			if (i.nodeType === 1) {
				if (i.hasAttributes()) for (let e of i.getAttributeNames()) if (e.endsWith(x)) {
					let t = u[o++], n = i.getAttribute(e).split(S), r = /([.?@])?(.*)/.exec(t);
					c.push({
						type: 1,
						index: a,
						name: r[2],
						strings: n,
						ctor: r[1] === "." ? _e : r[1] === "?" ? ve : r[1] === "@" ? ye : z
					}), i.removeAttribute(e);
				} else e.startsWith(S) && (c.push({
					type: 6,
					index: a
				}), i.removeAttribute(e));
				if (fe.test(i.tagName)) {
					let e = i.textContent.split(S), t = e.length - 1;
					if (t > 0) {
						i.textContent = y ? y.emptyScript : "";
						for (let n = 0; n < t; n++) i.append(e[n], w()), F.nextNode(), c.push({
							type: 2,
							index: ++a
						});
						i.append(e[t], w());
					}
				}
			} else if (i.nodeType === 8) {
				if (i.data === se) c.push({
					type: 2,
					index: a
				});
				else {
					let e = -1;
					for (; (e = i.data.indexOf(S, e + 1)) !== -1;) c.push({
						type: 7,
						index: a
					}), e += S.length - 1;
				}
			}
			a++;
		}
	}
	static createElement(e, t) {
		let n = C.createElement("template");
		return n.innerHTML = e, n;
	}
};
function L(e, t, n = e, r) {
	if (t === N) return t;
	let i = r === void 0 ? n._$Cl : n._$Co?.[r], a = T(t) ? void 0 : t._$litDirective$;
	return i?.constructor !== a && (i?._$AO?.(!1), a === void 0 ? i = void 0 : (i = new a(e), i._$AT(e, n, r)), r === void 0 ? n._$Cl = i : (n._$Co ??= [])[r] = i), i !== void 0 && (t = L(e, i._$AS(e, t.values), i, r)), t;
}
var ge = class {
	constructor(e, t) {
		this._$AV = [], this._$AN = void 0, this._$AD = e, this._$AM = t;
	}
	get parentNode() {
		return this._$AM.parentNode;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	u(e) {
		let { el: { content: t }, parts: n } = this._$AD, r = (e?.creationScope ?? C).importNode(t, !0);
		F.currentNode = r;
		let i = F.nextNode(), a = 0, o = 0, s = n[0];
		for (; s !== void 0;) {
			if (a === s.index) {
				let t;
				s.type === 2 ? t = new R(i, i.nextSibling, this, e) : s.type === 1 ? t = new s.ctor(i, s.name, s.strings, this, e) : s.type === 6 && (t = new be(i, this, e)), this._$AV.push(t), s = n[++o];
			}
			a !== s?.index && (i = F.nextNode(), a++);
		}
		return F.currentNode = C, r;
	}
	p(e) {
		let t = 0;
		for (let n of this._$AV) n !== void 0 && (n.strings === void 0 ? n._$AI(e[t]) : (n._$AI(e, n, t), t += n.strings.length - 2)), t++;
	}
}, R = class e {
	get _$AU() {
		return this._$AM?._$AU ?? this._$Cv;
	}
	constructor(e, t, n, r) {
		this.type = 2, this._$AH = P, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = n, this.options = r, this._$Cv = r?.isConnected ?? !0;
	}
	get parentNode() {
		let e = this._$AA.parentNode, t = this._$AM;
		return t !== void 0 && e?.nodeType === 11 && (e = t.parentNode), e;
	}
	get startNode() {
		return this._$AA;
	}
	get endNode() {
		return this._$AB;
	}
	_$AI(e, t = this) {
		e = L(this, e, t), T(e) ? e === P || e == null || e === "" ? (this._$AH !== P && this._$AR(), this._$AH = P) : e !== this._$AH && e !== N && this._(e) : e._$litType$ === void 0 ? e.nodeType === void 0 ? le(e) ? this.k(e) : this._(e) : this.T(e) : this.$(e);
	}
	O(e) {
		return this._$AA.parentNode.insertBefore(e, this._$AB);
	}
	T(e) {
		this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
	}
	_(e) {
		this._$AH !== P && T(this._$AH) ? this._$AA.nextSibling.data = e : this.T(C.createTextNode(e)), this._$AH = e;
	}
	$(e) {
		let { values: t, _$litType$: n } = e, r = typeof n == "number" ? this._$AC(e) : (n.el === void 0 && (n.el = I.createElement(me(n.h, n.h[0]), this.options)), n);
		if (this._$AH?._$AD === r) this._$AH.p(t);
		else {
			let e = new ge(r, this), n = e.u(this.options);
			e.p(t), this.T(n), this._$AH = e;
		}
	}
	_$AC(e) {
		let t = pe.get(e.strings);
		return t === void 0 && pe.set(e.strings, t = new I(e)), t;
	}
	k(t) {
		E(this._$AH) || (this._$AH = [], this._$AR());
		let n = this._$AH, r, i = 0;
		for (let a of t) i === n.length ? n.push(r = new e(this.O(w()), this.O(w()), this, this.options)) : r = n[i], r._$AI(a), i++;
		i < n.length && (this._$AR(r && r._$AB.nextSibling, i), n.length = i);
	}
	_$AR(e = this._$AA.nextSibling, t) {
		for (this._$AP?.(!1, !0, t); e !== this._$AB;) {
			let t = v(e).nextSibling;
			v(e).remove(), e = t;
		}
	}
	setConnected(e) {
		this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
	}
}, z = class {
	get tagName() {
		return this.element.tagName;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	constructor(e, t, n, r, i) {
		this.type = 1, this._$AH = P, this._$AN = void 0, this.element = e, this.name = t, this._$AM = r, this.options = i, n.length > 2 || n[0] !== "" || n[1] !== "" ? (this._$AH = Array(n.length - 1).fill(/* @__PURE__ */ new String()), this.strings = n) : this._$AH = P;
	}
	_$AI(e, t = this, n, r) {
		let i = this.strings, a = !1;
		if (i === void 0) e = L(this, e, t, 0), a = !T(e) || e !== this._$AH && e !== N, a && (this._$AH = e);
		else {
			let r = e, o, s;
			for (e = i[0], o = 0; o < i.length - 1; o++) s = L(this, r[n + o], t, o), s === N && (s = this._$AH[o]), a ||= !T(s) || s !== this._$AH[o], s === P ? e = P : e !== P && (e += (s ?? "") + i[o + 1]), this._$AH[o] = s;
		}
		a && !r && this.j(e);
	}
	j(e) {
		e === P ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
	}
}, _e = class extends z {
	constructor() {
		super(...arguments), this.type = 3;
	}
	j(e) {
		this.element[this.name] = e === P ? void 0 : e;
	}
}, ve = class extends z {
	constructor() {
		super(...arguments), this.type = 4;
	}
	j(e) {
		this.element.toggleAttribute(this.name, !!e && e !== P);
	}
}, ye = class extends z {
	constructor(e, t, n, r, i) {
		super(e, t, n, r, i), this.type = 5;
	}
	_$AI(e, t = this) {
		if ((e = L(this, e, t, 0) ?? P) === N) return;
		let n = this._$AH, r = e === P && n !== P || e.capture !== n.capture || e.once !== n.once || e.passive !== n.passive, i = e !== P && (n === P || r);
		r && this.element.removeEventListener(this.name, this, n), i && this.element.addEventListener(this.name, this, e), this._$AH = e;
	}
	handleEvent(e) {
		typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
	}
}, be = class {
	constructor(e, t, n) {
		this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = n;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	_$AI(e) {
		L(this, e);
	}
};
(0, _.litHtmlPolyfillSupport)?.(I, R), (_.litHtmlVersions ??= []).push("3.3.3");
var xe = (e, t, n) => {
	let r = n?.renderBefore ?? t, i = r._$litPart$;
	if (i === void 0) {
		let e = n?.renderBefore ?? null;
		r._$litPart$ = i = new R(t.insertBefore(w(), e), e, void 0, n ?? {});
	}
	return i._$AI(e), i;
}, B = globalThis, V = class extends g {
	constructor() {
		super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
	}
	createRenderRoot() {
		let e = super.createRenderRoot();
		return this.renderOptions.renderBefore ??= e.firstChild, e;
	}
	update(e) {
		let t = this.render();
		this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = xe(t, this.renderRoot, this.renderOptions);
	}
	connectedCallback() {
		super.connectedCallback(), this._$Do?.setConnected(!0);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._$Do?.setConnected(!1);
	}
	render() {
		return N;
	}
};
V._$litElement$ = !0, V.finalized = !0, B.litElementHydrateSupport?.({ LitElement: V }), (0, B.litElementPolyfillSupport)?.({ LitElement: V }), (B.litElementVersions ??= []).push("4.2.2");
// node_modules/@lit/reactive-element/decorators/custom-element.js
var Se = (e) => (t, n) => {
	n === void 0 ? customElements.define(e, t) : n.addInitializer(() => {
		customElements.define(e, t);
	});
}, Ce = {
	attribute: !0,
	type: String,
	converter: m,
	reflect: !1,
	hasChanged: h
}, we = (e = Ce, t, n) => {
	let { kind: r, metadata: i } = n, a = globalThis.litPropertyMetadata.get(i);
	if (a === void 0 && globalThis.litPropertyMetadata.set(i, a = /* @__PURE__ */ new Map()), r === "setter" && ((e = Object.create(e)).wrapped = !0), a.set(n.name, e), r === "accessor") {
		let { name: r } = n;
		return {
			set(n) {
				let i = t.get.call(this);
				t.set.call(this, n), this.requestUpdate(r, i, e, !0, n);
			},
			init(t) {
				return t !== void 0 && this.C(r, void 0, e, t), t;
			}
		};
	}
	if (r === "setter") {
		let { name: r } = n;
		return function(n) {
			let i = this[r];
			t.call(this, n), this.requestUpdate(r, i, e, !0, n);
		};
	}
	throw Error("Unsupported decorator location: " + r);
};
function H(e) {
	return (t, n) => typeof n == "object" ? we(e, t, n) : ((e, t, n) => {
		let r = t.hasOwnProperty(n);
		return t.constructor.createProperty(n, e), r ? Object.getOwnPropertyDescriptor(t, n) : void 0;
	})(e, t, n);
}
// node_modules/@lit/reactive-element/decorators/state.js
function U(e) {
	return H({
		...e,
		state: !0,
		attribute: !1
	});
}
// \0virtual:ha-repo-meta
var W = {
	name: "GamesFree",
	domain: "gamesfree",
	version: "0.1.0",
	githubRepo: "FaserF/ha-gamesfree",
	documentation: "https://github.com/FaserF/ha-gamesfree",
	issueTracker: "https://github.com/FaserF/ha-gamesfree/issues",
	codeowners: ["@FaserF"],
	license: "MIT",
	credits: [],
	readmeSections: [
		{
			id: "overview",
			title: "Overview",
			html: "<p><a href=\"https://github.com/FaserF/ha-gamesfree/actions/workflows/ci.yml/badge.svg\" target=\"_blank\" rel=\"noopener noreferrer\">![CI</a>](https://github.com/FaserF/ha-gamesfree/actions/workflows/ci.yml)</p>\n<p><a href=\"https://img.shields.io/github/downloads/FaserF/ha-gamesfree/latest/gamesfree.zip?label=Downloads%20(Current%20release\" target=\"_blank\" rel=\"noopener noreferrer\">![Downloads (Current release)</a>&amp;style=flat-square)](https://github.com/FaserF/ha-gamesfree/releases)</p>\n<p><a href=\"https://img.shields.io/github/v/release/FaserF/ha-gamesfree?style=flat-square\" target=\"_blank\" rel=\"noopener noreferrer\">![GitHub Release</a>](https://github.com/FaserF/ha-gamesfree/releases)</p>\n<p><a href=\"https://img.shields.io/github/license/FaserF/ha-gamesfree.svg?style=flat-square\" target=\"_blank\" rel=\"noopener noreferrer\">![License</a>](LICENSE)</p>\n<p><a href=\"https://img.shields.io/badge/HA-Marketplace-blue.svg?style=flat-square\" target=\"_blank\" rel=\"noopener noreferrer\">![Home Assistant Marketplace (fka HACS)</a>](https://my.home-assistant.io/redirect/marketplace_repository/?repository=FaserF/ha-gamesfree&amp;category=integration)</p>\n<p><a href=\"https://my.home-assistant.io/badges/config_flow_start.svg\" target=\"_blank\" rel=\"noopener noreferrer\">![Add to Home Assistant</a>](https://my.home-assistant.io/redirect/config_flow_start/?domain=gamesfree)</p>\n<p><a href=\"https://img.shields.io/badge/docs-Material--MkDocs-blue.svg?style=flat-square\" target=\"_blank\" rel=\"noopener noreferrer\">![Documentation</a>](https://faserf.github.io/ha-gamesfree/)</p>\n<p>Home Assistant custom integration to automatically track and claim free games from Epic Games, Amazon Prime Gaming, GOG, Steam, and Unreal Engine / Fab.</p>"
		},
		{
			id: "installation",
			title: "📦 Installation",
			html: "<h4>Home Assistant Marketplace (fka HACS) (Recommended)</h4>\n<p>1. Open <strong>Home Assistant Marketplace</strong> (or <strong>HACS</strong>) in Home Assistant.</p>\n<p>2. Search for <strong>ha-gamesfree</strong> (or add <code>https://github.com/FaserF/ha-gamesfree</code> as a custom repository).</p>\n<p>3. Download the integration and restart Home Assistant.</p>\n<p>4. Add the integration via <strong>Settings → Devices &amp; Services → Add Integration</strong> (<code>gamesfree</code>).</p>"
		},
		{
			id: "support-this-project",
			title: "❤️ Support This Project",
			html: "<p>&gt; Donations are completely voluntary and help cover test hardware and maintenance time.</p>\n<p><a href=\"https://img.shields.io/badge/Sponsor%20on-GitHub-%23EA4AAA?style=flat-square&amp;logo=github-sponsors&amp;logoColor=white\" target=\"_blank\" rel=\"noopener noreferrer\">![GitHub Sponsors</a>](https://github.com/sponsors/FaserF) <a href=\"https://img.shields.io/badge/Donate%20via-PayPal-%2300457C?style=flat-square&amp;logo=paypal&amp;logoColor=white\" target=\"_blank\" rel=\"noopener noreferrer\">![PayPal</a>](https://paypal.me/FaserF)</p>"
		},
		{
			id: "autonomous-agent-commands",
			title: "🤖 Autonomous Agent Commands",
			html: "<p>Interact with <code>faserf-hermes-agent[bot]</code> in issues and pull requests:</p>\n<ul>\n<li><code>@faserf-hermes-agent review</code> — Request an on-demand automated code review.</li>\n<li><code>@faserf-hermes-agent resolve</code> — Request autonomous investigation and bugfix PR generation.</li>\n<li><code>@faserf-hermes-agent help</code> — Display supported commands and capabilities.</li>\n</ul>"
		},
		{
			id: "contributing",
			title: "🤝 Contributing",
			html: "<p>Contributions, issues, and feature requests are welcome via the <a href=\"https://github.com/FaserF/ha-gamesfree/issues\" target=\"_blank\" rel=\"noopener noreferrer\">issues page</a>.</p>"
		},
		{
			id: "license",
			title: "📄 License",
			html: "<p>Distributed under the [MIT License](LICENSE).</p>"
		}
	]
}, Te = o`
  :host {
    display: block;
    min-height: 100vh;
    background: var(--primary-background-color, #111827);
    color: var(--primary-text-color, #f3f4f6);
    font-family: var(
      --paper-font-body1_-_font-family,
      Roboto,
      system-ui,
      -apple-system,
      sans-serif
    );
    -webkit-font-smoothing: antialiased;
    --accent: var(--primary-color, #03a9f4);
    --accent-fg: var(--text-primary-color, #ffffff);
    --surface: var(--ha-card-background, var(--card-background-color, #1c1c1c));
    --surface-2: var(--secondary-background-color, rgba(127, 127, 127, 0.08));
    --border: var(--divider-color, rgba(127, 127, 127, 0.22));
    --muted: var(--secondary-text-color, #9ca3af);
    --pos: var(--success-color, #10b981);
    --neg: var(--error-color, #ef4444);
    --warn: var(--warning-color, #f59e0b);
    --card-radius: var(--ha-card-border-radius, 12px);
  }

  * {
    box-sizing: border-box;
  }

  .ha-topbar {
    position: sticky;
    top: 0;
    z-index: 30;
    height: 56px;
    padding: 0 8px 0 6px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    background: var(--ha-ui-glass-elevated, var(--app-header-background-color, var(--surface)));
    color: var(--app-header-text-color, var(--primary-text-color));
    border-bottom: 1px solid var(--ha-ui-glass-border, var(--border));
    backdrop-filter: var(--ha-ui-glass-blur, blur(20px) saturate(160%));
    -webkit-backdrop-filter: var(--ha-ui-glass-blur, blur(20px) saturate(160%));
  }

  .ha-topbar-left,
  .ha-topbar-right {
    display: flex;
    align-items: center;
    gap: 4px;
    min-width: 0;
  }

  .ha-mobile-more-wrap {
    display: inline-flex;
    position: relative;
  }

  .ha-desktop-action {
    display: none !important;
  }

  @media (min-width: 520px) {
    .ha-mobile-more-wrap {
      display: none !important;
    }
    .ha-desktop-action {
      display: inline-flex !important;
    }
  }

  .ha-overflow-menu {
    position: absolute;
    top: 46px;
    right: 0;
    z-index: 60;
    min-width: 190px;
    background: var(--ha-ui-glass-elevated, var(--surface));
    border: 1px solid var(--ha-ui-glass-border, var(--border));
    border-radius: 12px;
    box-shadow: var(--ha-ui-shadow-float, 0 10px 28px rgba(0, 0, 0, 0.28));
    backdrop-filter: var(--ha-ui-glass-blur, blur(24px) saturate(165%));
    -webkit-backdrop-filter: var(--ha-ui-glass-blur, blur(24px) saturate(165%));
    padding: 6px;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .ha-overflow-item {
    border: none;
    background: transparent;
    color: var(--primary-text-color);
    font: inherit;
    font-size: 0.84rem;
    padding: 9px 10px;
    border-radius: 8px;
    text-align: left;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }

  .ha-overflow-item:hover {
    background: var(--surface-2);
  }

  .ha-topbar-title-wrap {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
    margin-left: 2px;
  }

  .ha-topbar-icon {
    width: 28px;
    height: 28px;
    border-radius: 8px;
    display: grid;
    place-items: center;
    flex-shrink: 0;
    background: color-mix(in srgb, var(--accent) 16%, transparent);
    color: var(--accent);
  }

  .ha-topbar-title {
    margin: 0;
    font-size: 1.05rem;
    font-weight: 600;
    letter-spacing: -0.01em;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .ha-icon-btn {
    position: relative;
    width: 40px;
    height: 40px;
    padding: 0;
    border: none;
    border-radius: 50%;
    background: transparent;
    color: var(--app-header-text-color, var(--primary-text-color));
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    flex-shrink: 0;
    transition: background 0.15s ease;
  }

  .ha-icon-btn:hover:not(:disabled) {
    background: var(--surface-2);
  }

  .ha-icon-btn.active {
    color: var(--accent);
    background: color-mix(in srgb, var(--accent) 14%, transparent);
  }

  .ha-icon-btn:disabled {
    opacity: 0.45;
    cursor: not-allowed;
  }

  .ha-badge-dot {
    position: absolute;
    top: 7px;
    right: 7px;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--accent);
    border: 2px solid var(--app-header-background-color, var(--surface));
  }

  @keyframes ha-spin {
    to {
      transform: rotate(360deg);
    }
  }

  .ha-spin {
    animation: ha-spin 0.9s linear infinite;
  }

  /* Revera-Style Floating Thumb Dock: glass pill + detached circular menu button */
  .ha-dock {
    position: fixed;
    left: 12px;
    right: 12px;
    bottom: calc(12px + env(safe-area-inset-bottom, 0px));
    z-index: 35;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    pointer-events: none;
  }

  .ha-nav-strip {
    pointer-events: auto;
    flex: 1 1 auto;
    max-width: 440px;
    display: flex;
    align-items: stretch;
    justify-content: space-around;
    gap: 4px;
    padding: 5px;
    border-radius: 999px;
    background: var(--ha-ui-glass-elevated, var(--surface));
    border: 1px solid var(--ha-ui-glass-border, var(--border));
    box-shadow: var(--ha-ui-glass-highlight), var(--ha-ui-shadow-float, 0 12px 32px rgba(0, 0, 0, 0.28));
    backdrop-filter: var(--ha-ui-glass-blur, blur(28px) saturate(180%));
    -webkit-backdrop-filter: var(--ha-ui-glass-blur, blur(28px) saturate(180%));
  }

  .ha-dock-action {
    pointer-events: auto;
    width: 54px;
    height: 54px;
    border-radius: 50%;
    flex-shrink: 0;
    display: grid;
    place-items: center;
    border: 1px solid var(--ha-ui-glass-border, var(--border));
    background: var(--ha-ui-glass-elevated, var(--surface));
    color: var(--primary-text-color);
    box-shadow: var(--ha-ui-glass-highlight), var(--ha-ui-shadow-float, 0 12px 32px rgba(0, 0, 0, 0.28));
    backdrop-filter: var(--ha-ui-glass-blur, blur(28px) saturate(180%));
    -webkit-backdrop-filter: var(--ha-ui-glass-blur, blur(28px) saturate(180%));
    cursor: pointer;
    transition: transform var(--ha-ui-spring-fast, 200ms ease), color 160ms ease, border-color 160ms ease;
  }

  .ha-dock-action:hover {
    border-color: var(--accent);
  }

  .ha-dock-action:active {
    transform: scale(0.94);
  }

  .ha-dock-action.active {
    color: var(--accent);
    border-color: color-mix(in srgb, var(--accent) 45%, var(--ha-ui-glass-border));
    background: color-mix(in srgb, var(--accent) 16%, var(--ha-ui-glass-elevated));
  }

  .ha-nav-strip button {
    flex: 1 1 0;
    min-width: 0;
    border: none;
    border-radius: 999px;
    padding: 7px 8px;
    background: transparent;
    color: var(--muted);
    font: inherit;
    font-size: 0.69rem;
    font-weight: 600;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 2px;
    cursor: pointer;
    transition: background 180ms ease, color 180ms ease, transform 140ms ease;
  }

  .ha-nav-strip button .ha-nav-label {
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .ha-nav-strip button:hover {
    color: var(--primary-text-color);
    background: var(--surface-2);
  }

  .ha-nav-strip button.active {
    background: color-mix(in srgb, var(--accent) 14%, transparent);
    color: var(--accent);
    font-weight: 600;
  }

  .ha-content {
    max-width: 1240px;
    margin: 0 auto;
    padding: 12px 12px calc(82px + env(safe-area-inset-bottom, 0px));
  }

  .ha-kpi-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
    margin-bottom: 12px;
  }

  .ha-desktop-only {
    display: none;
  }

  .ha-mobile-only {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .ha-mobile-row {
    background: var(--surface-2);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 10px 12px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
  }

  @keyframes ha-shimmer {
    0% {
      background-position: -200% 0;
    }
    100% {
      background-position: 200% 0;
    }
  }

  .ha-skeleton {
    border-radius: 10px;
    background: linear-gradient(
      90deg,
      var(--surface-2) 25%,
      color-mix(in srgb, var(--muted) 18%, transparent) 50%,
      var(--surface-2) 75%
    );
    background-size: 200% 100%;
    animation: ha-shimmer 1.3s ease-in-out infinite;
  }

  .ha-toast {
    position: fixed;
    left: 12px;
    right: 12px;
    bottom: calc(74px + env(safe-area-inset-bottom, 0px));
    z-index: 40;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 10px 14px;
    border-radius: 10px;
    background: var(--surface);
    color: var(--primary-text-color);
    border: 1px solid var(--border);
    border-left: 4px solid var(--accent);
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.22);
    font-size: 0.85rem;
  }

  .ha-toast.ok {
    border-left-color: var(--pos);
  }

  .ha-toast.err {
    border-left-color: var(--neg);
  }

  @media (min-width: 640px) {
    .ha-dock {
      bottom: 18px;
    }
    .ha-nav-strip {
      max-width: 520px;
      padding: 5px 8px;
    }
    .ha-nav-strip button {
      flex-direction: row;
      gap: 6px;
      padding: 9px 14px;
      font-size: 0.82rem;
    }
    .ha-content {
      padding: 18px 20px 104px;
    }
    .ha-kpi-grid {
      grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
      gap: 12px;
    }
    .ha-desktop-only {
      display: block;
    }
    .ha-mobile-only {
      display: none;
    }
    .ha-toast {
      left: auto;
      right: 20px;
      bottom: 20px;
      max-width: 420px;
    }
  }
`;
function Ee(e) {
	e.dispatchEvent(new CustomEvent("hass-toggle-menu", {
		bubbles: !0,
		composed: !0
	}));
	try {
		((window.parent?.document)?.querySelector("home-assistant"))?.dispatchEvent(new CustomEvent("hass-toggle-menu", {
			bubbles: !0,
			composed: !0
		}));
	} catch {}
}
function De() {
	try {
		if (window.parent && window.parent !== window) {
			if (window.parent.history.length > 1) {
				window.parent.history.back();
				return;
			}
			window.parent.location.assign("/");
			return;
		}
	} catch {}
	window.history.length > 1 ? window.history.back() : window.location.assign("/");
}
function Oe(e) {
	let t = e.showSidebarToggle ?? !0, n = e.showBack ?? !0;
	return M`
    <header class="ha-topbar">
      <div class="ha-topbar-left">
        ${t ? M`
              <button
                class="ha-icon-btn"
                title="Toggle Home Assistant sidebar"
                aria-label="Toggle Home Assistant sidebar"
                @click=${() => Ee(e.host)}
              >
                <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                  <path d="M3 6h18v2H3V6zm0 5h18v2H3v-2zm0 5h18v2H3v-2z" />
                </svg>
              </button>
            ` : P}
        ${n ? M`
              <button
                class="ha-icon-btn"
                title="Back to Home Assistant"
                aria-label="Back to Home Assistant"
                @click=${() => e.onBack ? e.onBack() : De()}
              >
                <svg width="21" height="21" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                  <path d="M20 11H7.83l5.59-5.59L12 4l-8 8 8 8 1.41-1.41L7.83 13H20v-2z" />
                </svg>
              </button>
            ` : P}
        <div class="ha-topbar-title-wrap">
          <div class="ha-topbar-icon" aria-hidden="true">${e.icon}</div>
          <h1 class="ha-topbar-title">${e.title}</h1>
        </div>
      </div>
      <div class="ha-topbar-right">${e.actions ?? P}</div>
    </header>
  `;
}
function ke(e, t, n, r = "Panel sections", i) {
	let a = M`
    <svg width="21" height="21" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M19.14 12.94c.04-.31.06-.63.06-.94 0-.31-.02-.63-.06-.94l2.03-1.58a.49.49 0 0 0 .12-.61l-1.92-3.32a.49.49 0 0 0-.59-.22l-2.39.96c-.5-.38-1.03-.7-1.62-.94l-.36-2.54a.484.484 0 0 0-.48-.41h-3.84c-.24 0-.43.17-.47.41l-.36 2.54c-.59.24-1.13.57-1.62.94l-2.39-.96a.49.49 0 0 0-.59.22L2.74 8.87c-.12.21-.08.47.12.61l2.03 1.58c-.04.31-.06.63-.06.94s.02.63.06.94l-2.03 1.58a.49.49 0 0 0-.12.61l1.92 3.32c.12.22.37.29.59.22l2.39-.96c.5.38 1.03.7 1.62.94l.36 2.54c.05.24.24.41.48.41h3.84c.24 0 .44-.17.47-.41l.36-2.54c.59-.24 1.13-.56 1.62-.94l2.39.96c.22.08.47 0 .59-.22l1.92-3.32c.12-.22.07-.47-.12-.61l-2.01-1.58zM12 15.6A3.6 3.6 0 1 1 12 8.4a3.6 3.6 0 0 1 0 7.2z"/>
    </svg>
  `;
	return M`
    <div class="ha-dock">
      <nav class="ha-nav-strip" aria-label=${r}>
        ${e.map((e) => M`
            <button
              class=${t === e.id ? "active" : ""}
              aria-current=${t === e.id ? "page" : "false"}
              @click=${() => n(e.id)}
            >
              ${e.icon ?? P}
              <span class="ha-nav-label">${e.shortLabel ?? e.label}</span>
            </button>
          `)}
      </nav>
      ${i ? M`
            <button
              class="ha-dock-action ${i.active ? "active" : ""}"
              title=${i.label ?? "Settings & About"}
              aria-label=${i.label ?? "Settings & About"}
              @click=${i.onClick}
            >
              ${i.icon ?? a}
            </button>
          ` : P}
    </div>
  `;
}
// node_modules/lit-html/directive.js
var Ae = {
	ATTRIBUTE: 1,
	CHILD: 2,
	PROPERTY: 3,
	BOOLEAN_ATTRIBUTE: 4,
	EVENT: 5,
	ELEMENT: 6
}, je = (e) => (...t) => ({
	_$litDirective$: e,
	values: t
}), Me = class {
	constructor(e) {}
	get _$AU() {
		return this._$AM._$AU;
	}
	_$AT(e, t, n) {
		this._$Ct = e, this._$AM = t, this._$Ci = n;
	}
	_$AS(e, t) {
		return this.update(e, t);
	}
	update(e, t) {
		return this.render(...t);
	}
}, G = class extends Me {
	constructor(e) {
		if (super(e), this.it = P, e.type !== Ae.CHILD) throw Error(this.constructor.directiveName + "() can only be used in child bindings");
	}
	render(e) {
		if (e === P || e == null) return this._t = void 0, this.it = e;
		if (e === N) return e;
		if (typeof e != "string") throw Error(this.constructor.directiveName + "() called with a non-string value");
		if (e === this.it) return this._t;
		this.it = e;
		let t = [e];
		return t.raw = t, this._t = {
			_$litType$: this.constructor.resultType,
			strings: t,
			values: []
		};
	}
};
G.directiveName = "unsafeHTML", G.resultType = 1;
var Ne = je(G), Pe = o`
  .ha-glass-card {
    background: var(--ha-ui-glass-bg);
    border: 1px solid var(--ha-ui-glass-border);
    border-radius: var(--card-radius, 14px);
    box-shadow: var(--ha-ui-glass-highlight), var(--ha-card-box-shadow, 0 4px 18px rgba(0, 0, 0, 0.08));
    backdrop-filter: var(--ha-ui-glass-blur);
    -webkit-backdrop-filter: var(--ha-ui-glass-blur);
    padding: 16px;
    margin-bottom: 12px;
    contain: layout style;
    transition:
      transform var(--ha-ui-spring-fast),
      border-color 160ms ease,
      box-shadow 180ms ease;
  }

  .ha-glass-card.interactive:hover {
    border-color: color-mix(in srgb, var(--accent) 42%, var(--ha-ui-glass-border));
    transform: translate3d(0, -1px, 0);
  }

  .ha-hero-card {
    position: relative;
    overflow: hidden;
    background:
      radial-gradient(
        120% 90% at 10% 0%,
        color-mix(in srgb, var(--accent) 16%, transparent) 0%,
        transparent 60%
      ),
      var(--ha-ui-glass-elevated);
    border: 1px solid color-mix(in srgb, var(--accent) 24%, var(--ha-ui-glass-border));
    border-radius: calc(var(--card-radius, 14px) + 2px);
    box-shadow: var(--ha-ui-glass-highlight), var(--ha-ui-shadow-soft);
    backdrop-filter: var(--ha-ui-glass-blur);
    -webkit-backdrop-filter: var(--ha-ui-glass-blur);
    padding: 18px 20px;
    margin-bottom: 14px;
  }

  .ha-hero-eyebrow {
    font-size: 0.74rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--muted);
  }

  .ha-hero-value {
    font-size: clamp(1.7rem, 3.6vw, 2.35rem);
    font-weight: 800;
    letter-spacing: -0.03em;
    margin: 4px 0 6px;
    line-height: 1.1;
  }

  .ha-hero-sub {
    font-size: 0.84rem;
    color: var(--muted);
  }

  .ha-ui-pill {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 0.75rem;
    font-weight: 600;
    padding: 3px 10px;
    border-radius: 999px;
    background: var(--surface-2);
    color: var(--primary-text-color);
    border: 1px solid transparent;
    white-space: nowrap;
  }

  .ha-ui-pill.pos {
    background: rgba(16, 185, 129, 0.14);
    border-color: rgba(16, 185, 129, 0.25);
    color: var(--pos);
  }

  .ha-ui-pill.neg {
    background: rgba(239, 68, 68, 0.14);
    border-color: rgba(239, 68, 68, 0.25);
    color: var(--neg);
  }

  .ha-ui-pill.warn {
    background: rgba(245, 158, 11, 0.14);
    border-color: rgba(245, 158, 11, 0.25);
    color: var(--warn);
  }

  .ha-ui-pill.accent {
    background: color-mix(in srgb, var(--accent) 16%, transparent);
    border-color: color-mix(in srgb, var(--accent) 30%, transparent);
    color: color-mix(in srgb, var(--accent) 82%, var(--primary-text-color));
  }

  .ha-ui-btn {
    border: 1px solid var(--ha-ui-glass-border);
    border-radius: 10px;
    padding: 8px 14px;
    cursor: pointer;
    font: inherit;
    font-size: 0.84rem;
    font-weight: 600;
    background: var(--surface);
    color: var(--primary-text-color);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    transition:
      transform 120ms var(--ha-ui-spring),
      border-color 160ms ease,
      background-color 160ms ease;
  }

  .ha-ui-btn:hover:not(:disabled) {
    border-color: var(--accent);
  }

  .ha-ui-btn:active:not(:disabled) {
    transform: scale(0.97);
  }

  .ha-ui-btn:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }

  .ha-ui-btn.primary {
    background: var(--accent);
    color: var(--accent-fg, #ffffff);
    border-color: transparent;
  }

  .ha-ui-modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 60;
    display: grid;
    place-items: center;
    padding: 16px;
    background: rgba(0, 0, 0, 0.56);
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
  }

  .ha-ui-modal {
    width: min(560px, 100%);
    max-height: 86vh;
    overflow-y: auto;
    border-radius: 16px;
    background: var(--ha-ui-glass-elevated);
    border: 1px solid var(--ha-ui-glass-border);
    box-shadow: var(--ha-ui-glass-highlight), var(--ha-ui-shadow-float);
    backdrop-filter: var(--ha-ui-glass-blur);
    -webkit-backdrop-filter: var(--ha-ui-glass-blur);
    padding: 18px 20px;
    animation: ha-modal-in 240ms var(--ha-ui-spring) both;
  }

  .ha-ui-empty {
    text-align: center;
    padding: 28px 16px;
    color: var(--muted);
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
  }

  .ha-ui-empty-title {
    font-size: 0.96rem;
    font-weight: 600;
    color: var(--primary-text-color);
  }

  .ha-ui-skeleton {
    position: relative;
    overflow: hidden;
    border-radius: 12px;
    background: var(--surface-2);
    contain: strict;
  }

  .ha-ui-skeleton::after {
    content: "";
    position: absolute;
    inset: 0;
    background: linear-gradient(
      90deg,
      transparent 0%,
      color-mix(in srgb, var(--muted) 16%, transparent) 50%,
      transparent 100%
    );
    animation: ha-shimmer-gpu 1.35s var(--ha-ui-spring) infinite;
    will-change: transform;
  }

  @keyframes ha-shimmer-gpu {
    from {
      transform: translate3d(-100%, 0, 0);
    }
    to {
      transform: translate3d(100%, 0, 0);
    }
  }
`;
function K(e, t = "neutral") {
	return M`<span class="ha-ui-pill ${t === "neutral" ? "" : t}">${e}</span>`;
}
function q(e) {
	return M`
    <section class="ha-hero-card gpu-layer">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap">
        <div>
          <div class="ha-hero-eyebrow">${e.eyebrow}</div>
          <div class="ha-hero-value">${e.value}</div>
          ${e.subtitle ? M`<div class="ha-hero-sub">${e.subtitle}</div>` : P}
        </div>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
          ${e.badge ?? P}
          ${e.actions ?? P}
        </div>
      </div>
    </section>
  `;
}
function Fe(e = 4, t = 88) {
	return M`
    <div class="ha-kpi-grid" aria-busy="true" aria-label="Loading">
      ${Array.from({ length: e }).map(() => M`<div class="ha-ui-skeleton" style="height:${t}px"></div>`)}
    </div>
  `;
}
function Ie(e = 4, t = 44) {
	return M`
    <div style="display:flex;flex-direction:column;gap:8px" aria-busy="true">
      ${Array.from({ length: e }).map(() => M`<div class="ha-ui-skeleton" style="height:${t}px"></div>`)}
    </div>
  `;
}
function J(e) {
	return M`
    <div class="ha-ui-empty">
      <div class="ha-ui-empty-title">${e.title}</div>
      ${e.subtitle ? M`<div style="font-size:0.84rem;max-width:380px">${e.subtitle}</div>` : P}
      ${e.actionLabel && e.onAction ? M`<button class="ha-ui-btn primary" @click=${e.onAction}>${e.actionLabel}</button>` : P}
    </div>
  `;
}
function Le(e) {
	return e.open ? M`
    <div
      class="ha-ui-modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-label=${e.title}
      @click=${(t) => {
		t.target === t.currentTarget && e.onClose();
	}}
    >
      <div class="ha-ui-modal gpu-layer">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:12px">
          <h3 style="margin:0;font-size:1.05rem;font-weight:700">${e.title}</h3>
          <button class="ha-icon-btn" aria-label="Close" @click=${e.onClose}>✕</button>
        </div>
        <div>${e.body}</div>
        ${e.footer ? M`<div style="margin-top:14px;display:flex;justify-content:flex-end;gap:8px">${e.footer}</div>` : P}
      </div>
    </div>
  ` : P;
}
// shared/ha-ui/about-view.ts
var Re = o`
  .ha-subtabs {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 14px;
  }
  .ha-subtab {
    border: 1px solid var(--ha-ui-glass-border);
    background: var(--ha-ui-glass-bg);
    color: var(--muted);
    border-radius: 999px;
    padding: 6px 14px;
    font: inherit;
    font-size: 0.8rem;
    font-weight: 600;
    cursor: pointer;
    transition: all 180ms var(--ha-ui-spring);
  }
  .ha-subtab.active {
    background: var(--accent);
    color: var(--accent-fg, #fff);
    border-color: transparent;
  }
  .ha-link-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 10px;
    margin-bottom: 12px;
  }
  .ha-link-tile {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 12px 14px;
    border-radius: 12px;
    background: var(--surface-2);
    border: 1px solid var(--ha-ui-glass-border);
    color: var(--primary-text-color);
    text-decoration: none;
    transition: transform var(--ha-ui-spring-fast), border-color 180ms ease;
  }
  .ha-link-tile:hover {
    border-color: var(--accent);
    transform: translate3d(0, -1px, 0);
  }
  .ha-md h4 {
    margin: 14px 0 6px;
    font-size: 0.94rem;
    color: var(--primary-text-color);
  }
  .ha-md p,
  .ha-md li {
    font-size: 0.85rem;
    line-height: 1.55;
    color: var(--primary-text-color);
  }
  .ha-md code {
    padding: 1px 5px;
    border-radius: 5px;
    background: var(--surface-2);
    font-size: 0.8em;
  }
  .ha-md pre {
    overflow-x: auto;
    padding: 10px 12px;
    border-radius: 10px;
    background: var(--surface-2);
    border: 1px solid var(--ha-ui-glass-border);
    font-size: 0.78rem;
  }
  .ha-md a {
    color: var(--accent);
  }
  .ha-issue-row {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 10px;
    padding: 10px 0;
    border-bottom: 1px solid var(--ha-ui-glass-border);
    text-decoration: none;
    color: inherit;
  }
  .ha-issue-row:last-child {
    border-bottom: none;
  }
  .ha-issue-row:hover strong {
    color: var(--accent);
  }
`;
async function ze(e) {
	if (!e) return [];
	let t = await fetch(`https://api.github.com/repos/${e}/issues?state=open&per_page=8`, { headers: { Accept: "application/vnd.github+json" } });
	if (!t.ok) throw Error(`GitHub API ${t.status}`);
	return (await t.json()).filter((e) => !e.pull_request);
}
function Be(e, t, n, r) {
	let i = e.issueTracker ? `${e.issueTracker.replace(/\/$/, "")}/new/choose` : "";
	return M`
    <div class="ha-tab-enter">
      ${q({
		eyebrow: e.domain,
		value: e.name,
		subtitle: `License: ${e.license}${e.codeowners.length ? ` • Maintainers: ${e.codeowners.join(", ")}` : ""}`,
		badge: K(`v${e.version}`, "accent"),
		actions: i ? M`
              <a class="ha-ui-btn primary" href=${i} target="_blank" rel="noopener noreferrer">
                Report Issue
              </a>
            ` : void 0
	})}

      <div class="ha-subtabs" role="tablist" aria-label="About sections">
        <button class="ha-subtab ${t.subTab === "overview" ? "active" : ""}" @click=${() => n({ subTab: "overview" })}>
          Overview & Credits
        </button>
        <button class="ha-subtab ${t.subTab === "readme" ? "active" : ""}" @click=${() => n({ subTab: "readme" })}>
          README (${e.readmeSections.length})
        </button>
        <button class="ha-subtab ${t.subTab === "issues" ? "active" : ""}" @click=${() => n({ subTab: "issues" })}>
          Open Issues ${t.issues ? `(${t.issues.length})` : ""}
        </button>
      </div>

      ${t.subTab === "overview" ? M`
            <div class="ha-link-grid">
              ${e.documentation ? M`
                    <a class="ha-link-tile" href=${e.documentation} target="_blank" rel="noopener noreferrer">
                      <span class="ha-hero-eyebrow">Repository</span>
                      <strong>GitHub & Docs ↗</strong>
                    </a>
                  ` : P}
              ${e.issueTracker ? M`
                    <a class="ha-link-tile" href=${e.issueTracker} target="_blank" rel="noopener noreferrer">
                      <span class="ha-hero-eyebrow">Support</span>
                      <strong>Issue Tracker ↗</strong>
                    </a>
                  ` : P}
              <div class="ha-link-tile">
                <span class="ha-hero-eyebrow">License</span>
                <strong>${e.license}</strong>
              </div>
            </div>

            <div class="ha-glass-card">
              <div class="ha-hero-eyebrow">Credits & Attribution</div>
              <p style="margin:8px 0 0;font-size:0.86rem;line-height:1.5">
                Built with the <strong>HA-UI Standard</strong>${e.codeowners.length ? ` (${e.codeowners.join(", ")})` : ""}.
              </p>
              ${e.credits.length ? M`
                    <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:10px">
                      ${e.credits.map((e) => K(e, "neutral"))}
                    </div>
                  ` : P}
            </div>
          ` : t.subTab === "readme" ? Ve(e, t, n) : He(e, t, i, r)}
    </div>
  `;
}
function Ve(e, t, n) {
	if (!e.readmeSections.length) return J({
		title: "No README found",
		subtitle: "Add a README.md to the repository root."
	});
	let r = e.readmeSections.find((e) => e.id === t.readmeSectionId) ?? e.readmeSections[0];
	return M`
    <div class="ha-subtabs" aria-label="README chapters">
      ${e.readmeSections.map((e) => M`
          <button
            class="ha-subtab ${e.id === r.id ? "active" : ""}"
            @click=${() => n({ readmeSectionId: e.id })}
          >
            ${e.title}
          </button>
        `)}
    </div>
    <div class="ha-glass-card ha-md">
      <h3 style="margin:0 0 8px;font-size:1.05rem">${r.title}</h3>
      ${Ne(r.html)}
    </div>
  `;
}
function He(e, t, n, r) {
	if (t.issuesLoading) return Ie(4, 52);
	if (t.issuesError) return J({
		title: "Could not load GitHub issues",
		subtitle: t.issuesError,
		actionLabel: r ? "Retry" : void 0,
		onAction: r
	});
	let i = t.issues ?? [];
	return i.length ? M`
    <div class="ha-glass-card">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
        <span class="ha-hero-eyebrow">Open GitHub Issues (${e.githubRepo})</span>
        ${r ? M`<button class="ha-ui-btn" style="padding:4px 10px;font-size:0.76rem" @click=${r}>Refresh</button>` : P}
      </div>
      ${i.map((e) => M`
          <a class="ha-issue-row" href=${e.html_url} target="_blank" rel="noopener noreferrer">
            <div>
              <strong>#${e.number} ${e.title}</strong>
              <div style="font-size:0.76rem;color:var(--muted);margin-top:3px">
                Opened ${e.created_at.slice(0, 10)}
              </div>
            </div>
            <div style="display:flex;gap:4px;flex-wrap:wrap">
              ${(e.labels ?? []).slice(0, 2).map((e) => K(e.name, "accent"))}
            </div>
          </a>
        `)}
    </div>
  ` : J({
		title: "No Open Issues",
		subtitle: e.githubRepo ? `Everything looks clean in ${e.githubRepo}.` : "No GitHub repository linked.",
		actionLabel: n ? "Open New Issue" : void 0,
		onAction: n ? () => window.open(n, "_blank", "noopener,noreferrer") : void 0
	});
}
o`
  .ha-chat-shell {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .ha-chat-feed {
    display: flex;
    flex-direction: column;
    gap: 10px;
    max-height: 52vh;
    overflow-y: auto;
    padding: 4px 2px;
  }
  .ha-chat-msg {
    max-width: min(86%, 620px);
    padding: 11px 14px;
    border-radius: 16px;
    border: 1px solid var(--ha-ui-glass-border);
    background: var(--ha-ui-glass-bg);
    backdrop-filter: var(--ha-ui-glass-blur);
    -webkit-backdrop-filter: var(--ha-ui-glass-blur);
    animation: ha-tab-enter 220ms var(--ha-ui-spring) both;
  }
  .ha-chat-msg.user {
    align-self: flex-end;
    background: color-mix(in srgb, var(--accent) 18%, var(--ha-ui-glass-elevated));
    border-color: color-mix(in srgb, var(--accent) 34%, var(--ha-ui-glass-border));
    border-bottom-right-radius: 5px;
  }
  .ha-chat-msg.assistant {
    align-self: flex-start;
    border-bottom-left-radius: 5px;
  }
  .ha-chat-msg.system {
    align-self: center;
    max-width: 100%;
    font-size: 0.8rem;
    color: var(--muted);
  }
  .ha-chat-meta {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    font-size: 0.72rem;
    color: var(--muted);
    margin-bottom: 4px;
  }
  .ha-chat-body {
    margin: 0;
    font-size: 0.88rem;
    line-height: 1.48;
    white-space: pre-wrap;
    word-break: break-word;
  }
  .ha-chat-composer {
    display: flex;
    gap: 8px;
    align-items: flex-end;
    padding: 8px;
    border-radius: 16px;
    background: var(--ha-ui-glass-elevated);
    border: 1px solid var(--ha-ui-glass-border);
    backdrop-filter: var(--ha-ui-glass-blur);
    -webkit-backdrop-filter: var(--ha-ui-glass-blur);
  }
  .ha-chat-input {
    flex: 1 1 auto;
    min-height: 40px;
    max-height: 140px;
    resize: vertical;
    border: none;
    background: transparent;
    color: var(--primary-text-color);
    font: inherit;
    font-size: 0.88rem;
    padding: 6px 8px;
    outline: none;
  }
`;
// shared/ha-ui/config-view.ts
var Ue = o`
  .ha-cfg-field {
    display: flex;
    flex-direction: column;
    gap: 5px;
    margin-bottom: 12px;
  }
  .ha-cfg-label {
    font-size: 0.78rem;
    font-weight: 600;
    color: var(--primary-text-color);
  }
  .ha-cfg-input,
  .ha-cfg-select {
    width: 100%;
    padding: 9px 12px;
    border-radius: 10px;
    border: 1px solid var(--ha-ui-glass-border);
    background: var(--surface-2);
    color: var(--primary-text-color);
    font: inherit;
    font-size: 0.86rem;
  }
  .ha-cfg-toggle-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    padding: 10px 12px;
    border-radius: 10px;
    background: var(--surface-2);
    border: 1px solid var(--ha-ui-glass-border);
    margin-bottom: 10px;
  }
`;
async function We(e, t, n) {
	let r = await e.callApi("GET", `config/config_entries/entry?domain=${encodeURIComponent(t)}`);
	if (!r.length) return {
		entries: [],
		flow: null,
		values: {},
		loading: !1
	};
	let i = r.find((e) => e.entry_id === n) ?? r[0];
	if (i.supports_options === !1) return {
		entries: r,
		selectedEntryId: i.entry_id,
		flow: null,
		values: {},
		loading: !1
	};
	let a = await e.callApi("POST", "config/config_entries/options/flow", { handler: i.entry_id }), o = {};
	for (let e of a.data_schema ?? []) {
		let t = e.description?.suggested_value;
		o[e.name] = t === void 0 ? e.default ?? "" : t;
	}
	return {
		entries: r,
		selectedEntryId: i.entry_id,
		flow: a,
		values: o,
		loading: !1,
		error: ""
	};
}
async function Ge(e, t, n) {
	return e.callApi("POST", `config/config_entries/options/flow/${t}`, n);
}
function Ke(e) {
	return e.replace(/_/g, " ").replace(/\b\w/g, (e) => e.toUpperCase());
}
function qe(e, t, n, r, i) {
	if (t.loading) return Ie(4, 54);
	let a = t.entries ?? [];
	if (!a.length) return J({
		title: "No Config Entries Found",
		subtitle: `Configure ${e} in Home Assistant Settings -> Devices & Services.`,
		actionLabel: "Open HA Integrations",
		onAction: () => window.parent?.location?.assign("/config/integrations")
	});
	let o = a.find((e) => e.entry_id === t.selectedEntryId) ?? a[0], s = t.flow?.data_schema ?? [];
	return M`
    <div class="ha-tab-enter">
      ${q({
		eyebrow: "Integration Config",
		value: o.title || e,
		subtitle: `Entry state: ${o.state}`,
		badge: K(o.state === "loaded" ? "Loaded" : o.state, o.state === "loaded" ? "pos" : "warn"),
		actions: M`
          <a class="ha-ui-btn" href=${`/config/integrations/integration/${e}`} target="_top">
            HA Settings ↗
          </a>
        `
	})}

      ${a.length > 1 ? M`
            <div class="ha-glass-card">
              <label class="ha-cfg-label" for="ha-cfg-entry">Config Entry</label>
              <select
                id="ha-cfg-entry"
                class="ha-cfg-select"
                .value=${o.entry_id}
                @change=${(e) => i(e.target.value)}
              >
                ${a.map((e) => M`<option value=${e.entry_id}>${e.title}</option>`)}
              </select>
            </div>
          ` : P}

      <div class="ha-glass-card">
        ${s.length ? M`
              ${s.map((e) => Je(e, t.values[e.name], n))}
              ${t.error ? M`<div style="color:var(--neg);font-size:0.84rem;margin-bottom:10px">${t.error}</div>` : P}
              ${t.savedMsg ? M`<div style="color:var(--pos);font-size:0.84rem;margin-bottom:10px">${t.savedMsg}</div>` : P}
              <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:8px">
                <button class="ha-ui-btn" ?disabled=${t.saving} @click=${() => i(o.entry_id)}>Reset</button>
                <button class="ha-ui-btn primary" ?disabled=${t.saving} @click=${r}>
                  ${t.saving ? "Saving..." : "Save Options"}
                </button>
              </div>
            ` : J({
		title: "No Inline Options Available",
		subtitle: "This integration uses multi-step or entity-based configuration in Home Assistant Settings.",
		actionLabel: "Open in HA Settings",
		onAction: () => window.parent?.location?.assign(`/config/integrations/integration/${e}`)
	})}
      </div>
    </div>
  `;
}
function Je(e, t, n) {
	let r = Ke(e.name);
	if (e.type === "boolean" || e.selector?.boolean !== void 0) return M`
      <label class="ha-cfg-toggle-row">
        <span class="ha-cfg-label">${r}</span>
        <input
          type="checkbox"
          .checked=${!!t}
          @change=${(t) => n(e.name, t.target.checked)}
        />
      </label>
    `;
	let i = e.options ?? e.selector?.select?.options;
	if (i) {
		let a = Array.isArray(i) ? i.map((e) => Array.isArray(e) ? [String(e[0]), String(e[1])] : [String(e), String(e)]) : Object.entries(i).map(([e, t]) => [e, String(t)]);
		return M`
      <div class="ha-cfg-field">
        <label class="ha-cfg-label">${r}</label>
        <select
          class="ha-cfg-select"
          .value=${String(t ?? "")}
          @change=${(t) => n(e.name, t.target.value)}
        >
          ${a.map(([e, t]) => M`<option value=${e}>${t}</option>`)}
        </select>
      </div>
    `;
	}
	let a = e.type === "integer" || e.type === "float" || !!e.selector?.number, o = e.name.includes("token") || e.name.includes("password") || e.name.includes("key");
	return M`
    <div class="ha-cfg-field">
      <label class="ha-cfg-label">${r}</label>
      <input
        class="ha-cfg-input"
        type=${a ? "number" : o ? "password" : "text"}
        .value=${String(t ?? "")}
        @input=${(t) => {
		let r = t.target.value;
		n(e.name, a ? r === "" ? 0 : Number(r) : r);
	}}
      />
    </div>
  `;
}
// shared/ha-ui/tokens.css.ts
var Ye = o`
  :host {
    --ha-ui-spring: var(--faserf-spring, cubic-bezier(0.22, 1, 0.36, 1));
    --ha-ui-spring-fast: var(--faserf-spring-fast, 180ms cubic-bezier(0.22, 1, 0.36, 1));
    --ha-ui-spring-slow: var(--faserf-spring-slow, 320ms cubic-bezier(0.19, 1, 0.22, 1));

    --ha-ui-glass-bg: var(--faserf-glass-bg, color-mix(in srgb, var(--ha-card-background, var(--card-background-color, #1c1c1c)) 76%, transparent));
    --ha-ui-glass-elevated: var(--faserf-glass-elevated, color-mix(in srgb, var(--ha-card-background, var(--card-background-color, #1c1c1c)) 88%, transparent));
    --ha-ui-glass-border: var(--faserf-glass-border, color-mix(in srgb, var(--primary-text-color, #ffffff) 11%, transparent));
    --ha-ui-glass-highlight: var(--faserf-glass-highlight, inset 0 1px 0 color-mix(in srgb, var(--primary-text-color, #ffffff) 8%, transparent));
    --ha-ui-glass-blur: var(--faserf-glass-blur, blur(26px) saturate(170%));
    --ha-ui-shadow-soft: var(--faserf-shadow-soft, 0 8px 28px rgba(0, 0, 0, 0.14));
    --ha-ui-shadow-float: var(--faserf-shadow-float, 0 14px 36px rgba(0, 0, 0, 0.28));
  }

  .gpu-layer {
    transform: translate3d(0, 0, 0);
    backface-visibility: hidden;
    will-change: transform, opacity;
    contain: layout style;
  }

  .ha-ui-spring {
    touch-action: manipulation;
    -webkit-tap-highlight-color: transparent;
    transition:
      transform var(--ha-ui-spring-slow),
      opacity 220ms var(--ha-ui-spring),
      border-color 160ms ease,
      background-color 160ms ease,
      box-shadow 180ms ease;
  }

  @keyframes ha-tab-enter {
    from {
      opacity: 0;
      transform: translate3d(0, 8px, 0);
    }
    to {
      opacity: 1;
      transform: translate3d(0, 0, 0);
    }
  }

  .ha-tab-enter {
    animation: ha-tab-enter 240ms var(--ha-ui-spring) both;
  }

  @keyframes ha-modal-in {
    from {
      opacity: 0;
      transform: translate3d(0, 12px, 0) scale(0.985);
    }
    to {
      opacity: 1;
      transform: translate3d(0, 0, 0) scale(1);
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .ha-ui-spring,
    .ha-tab-enter,
    .ha-skeleton,
    .ha-ui-skeleton,
    .ha-ui-skeleton::after {
      animation: none !important;
      transition: none !important;
    }
  }
`;
// panel/src/auth-modal.ts
function Xe(e, t, n) {
	return M`
    <div class="gf-pill-row" role="tablist">
      ${e.map((e) => M`
          <button
            type="button"
            class="gf-pill ${t === e.id ? "active" : ""}"
            @click=${() => n(e.id)}
          >
            ${e.label}
          </button>
        `)}
    </div>
  `;
}
function Ze(e, t) {
	return M`
    <div class="gf-meta-grid">
      <div class="ha-cfg-field">
        <label class="ha-cfg-label">Account Label</label>
        <input
          class="ha-cfg-input"
          type="text"
          .value=${e.accountLabel}
          placeholder="Primary"
          @input=${(e) => t.onUpdate({ accountLabel: e.target.value })}
        />
      </div>
      <label class="gf-check-row">
        <input
          type="checkbox"
          .checked=${e.autoClaim}
          @change=${(e) => t.onUpdate({ autoClaim: e.target.checked })}
        />
        <span>Enable Auto-Claim for this account</span>
      </label>
    </div>
  `;
}
function Qe(e, t, n, r) {
	let i = n?.oauth_urls?.[e] || "#", a = e === "epic" || e === "unreal", o = a ? "Paste the authorizationCode or the full JSON shown after signing in:" : "After redirect to the blank embed.gog.com page, copy the full URL from your address bar and paste it here:";
	return M`
    <div class="gf-step-box">
      <div class="gf-step-num">Step 1</div>
      <div class="gf-step-body">
        <p class="ha-ui-muted">Sign in with your ${t.label} account in a new browser tab.</p>
        <a class="ha-ui-btn primary" href=${i} target="_blank" rel="noopener noreferrer">
          Open ${a ? "Epic Games" : "GOG"} Login ↗
        </a>
      </div>
    </div>
    <div class="gf-step-box">
      <div class="gf-step-num">Step 2</div>
      <div class="gf-step-body">
        <p class="ha-ui-muted">${o}</p>
        <input
          class="ha-cfg-input"
          type="text"
          .value=${t.oauthCode}
          placeholder=${a ? "e.g. a1b2c3d4... or {\"authorizationCode\":...}" : "https://embed.gog.com/on_login_success?code=..."}
          @input=${(e) => r.onUpdate({ oauthCode: e.target.value })}
        />
        <button
          type="button"
          class="ha-ui-btn primary"
          ?disabled=${t.busy || !t.oauthCode.trim()}
          @click=${() => r.onSubmitOAuth()}
        >
          ${t.busy ? "Validating..." : `Connect ${t.label}`}
        </button>
      </div>
    </div>
  `;
}
function $e(e, t, n) {
	return M`
    ${Xe([
		{
			id: "qr",
			label: "QR Code (Recommended)"
		},
		{
			id: "credentials",
			label: "Password & Guard"
		},
		...t?.steam_online_available ? [{
			id: "steam_online",
			label: "HA Steam Integration"
		}] : [],
		{
			id: "cookie",
			label: "Cookie"
		}
	], e.method, (t) => {
		n.onUpdate({
			method: t,
			error: "",
			info: ""
		}), t === "qr" && !e.steamQrImage && n.onSteamQrStart();
	})}
    ${e.method === "qr" ? M`
          <div class="gf-qr-wrap">
            ${e.steamQrImage ? M`
                  <div class="gf-qr-card">
                    <img src=${e.steamQrImage} alt="Steam QR Code" class="gf-qr-img" />
                  </div>
                  <p class="ha-ui-muted" style="text-align:center">
                    Scan with the <strong>Steam Mobile App</strong> — login completes automatically.
                  </p>
                  <div class="gf-actions-center">
                    ${e.steamQrUrl ? M`<a class="ha-ui-btn" href=${e.steamQrUrl} target="_blank" rel="noopener noreferrer">Open in Steam App ↗</a>` : P}
                    <button type="button" class="ha-ui-btn" ?disabled=${e.busy} @click=${() => n.onSteamQrStart()}>
                      Refresh QR
                    </button>
                  </div>
                ` : M`
                  <p class="ha-ui-muted">Generating Steam QR code...</p>
                  <button type="button" class="ha-ui-btn primary" ?disabled=${e.busy} @click=${() => n.onSteamQrStart()}>
                    Generate QR Code
                  </button>
                `}
          </div>
        ` : P}
    ${e.method === "credentials" ? e.steamNeedGuard ? M`
            <div class="ha-cfg-field">
              <label class="ha-cfg-label">Steam Guard / Email 2FA Code</label>
              <input
                class="ha-cfg-input"
                type="text"
                .value=${e.guardCode}
                placeholder="5-character Steam Guard code"
                @input=${(e) => n.onUpdate({ guardCode: e.target.value })}
              />
            </div>
            <button
              type="button"
              class="ha-ui-btn primary"
              ?disabled=${e.busy || !e.guardCode.trim()}
              @click=${() => n.onSteamGuardSubmit()}
            >
              ${e.busy ? "Verifying..." : "Submit Steam Guard Code"}
            </button>
          ` : M`
            <div class="ha-cfg-field">
              <label class="ha-cfg-label">Steam Username</label>
              <input
                class="ha-cfg-input"
                type="text"
                .value=${e.username}
                @input=${(e) => n.onUpdate({ username: e.target.value })}
              />
            </div>
            <div class="ha-cfg-field">
              <label class="ha-cfg-label">Password</label>
              <input
                class="ha-cfg-input"
                type="password"
                .value=${e.password}
                @input=${(e) => n.onUpdate({ password: e.target.value })}
              />
            </div>
            <button
              type="button"
              class="ha-ui-btn primary"
              ?disabled=${e.busy || !e.username.trim() || !e.password}
              @click=${() => n.onSteamCredentials()}
            >
              ${e.busy ? "Signing in..." : "Sign in to Steam"}
            </button>
          ` : P}
    ${e.method === "steam_online" ? M`
          <p class="ha-ui-muted">Import API key & Steam ID directly from your configured Home Assistant Steam integration.</p>
          <button type="button" class="ha-ui-btn primary" ?disabled=${e.busy} @click=${() => n.onSteamOnlineImport()}>
            ${e.busy ? "Importing..." : "Import Official Steam Account"}
          </button>
        ` : P}
    ${e.method === "cookie" ? Y(e, n, "steamLoginSecure=...; sessionid=...") : P}
  `;
}
function Y(e, t, n) {
	return M`
    <div class="ha-cfg-field">
      <label class="ha-cfg-label">Session Cookie Header</label>
      <textarea
        class="ha-cfg-input"
        rows="3"
        .value=${e.cookie}
        placeholder=${n}
        @input=${(e) => t.onUpdate({ cookie: e.target.value })}
      ></textarea>
    </div>
    <button
      type="button"
      class="ha-ui-btn primary"
      ?disabled=${e.busy || !e.cookie.trim()}
      @click=${() => t.onSubmitCookie()}
    >
      ${e.busy ? "Validating..." : "Save Cookie Session"}
    </button>
  `;
}
function et(e, t, n) {
	if (!e.open) return P;
	let r = e.store, i = M`
    <div class="gf-modal-content">
      ${Ze(e, n)}
      ${r === "unreal" ? M`
            ${Xe([{
		id: "epic_link",
		label: "Link Epic Account (1-Click)"
	}, {
		id: "oauth",
		label: "Separate Epic Login"
	}], e.method, (e) => n.onUpdate({
		method: e,
		error: "",
		info: ""
	}))}
            ${e.method === "epic_link" ? M`
                  <p class="ha-ui-muted">
                    Fab / Unreal Engine shares authentication with your Epic Games account.
                    ${t?.epic_configured ? "Your Epic account is ready to link." : "Connect Epic Games Store first, or use Separate Epic Login."}
                  </p>
                  <button
                    type="button"
                    class="ha-ui-btn primary"
                    ?disabled=${e.busy || !t?.epic_configured}
                    @click=${() => n.onLinkEpic()}
                  >
                    ${e.busy ? "Linking..." : "Link Epic Games Account"}
                  </button>
                ` : Qe("unreal", e, t, n)}
          ` : P}
      ${r === "epic" || r === "gog" ? Qe(r, e, t, n) : P}
      ${r === "steam" ? $e(e, t, n) : P}
      ${r === "prime" ? M`
            ${t?.browserless_configured ? M`
                  <div class="ha-cfg-field">
                    <label class="ha-cfg-label">Amazon Email</label>
                    <input class="ha-cfg-input" type="email" .value=${e.username} @input=${(e) => n.onUpdate({ username: e.target.value })} />
                  </div>
                  <div class="ha-cfg-field">
                    <label class="ha-cfg-label">Password</label>
                    <input class="ha-cfg-input" type="password" .value=${e.password} @input=${(e) => n.onUpdate({ password: e.target.value })} />
                  </div>
                  <div class="ha-cfg-field">
                    <label class="ha-cfg-label">2FA OTP Code (Optional)</label>
                    <input class="ha-cfg-input" type="text" .value=${e.guardCode} @input=${(e) => n.onUpdate({ guardCode: e.target.value })} />
                  </div>
                  <button type="button" class="ha-ui-btn primary" ?disabled=${e.busy || !e.username.trim() || !e.password} @click=${() => n.onSubmitPrime()}>
                    ${e.busy ? "Signing in..." : "Sign in via Browserless"}
                  </button>
                ` : M`
                  <div class="gf-banner warn">
                    <strong>Browserless not configured.</strong> Amazon Prime Gaming login requires a Browserless URL in Integration Settings, or a manual session cookie below.
                    <button type="button" class="ha-ui-btn" style="margin-top:8px" @click=${() => n.onOpenSettings()}>
                      Open Integration Settings
                    </button>
                  </div>
                  ${Y(e, n, "session-id=...; ubid-main=...; at-main=...")}
                `}
          ` : P}
      ${r === "epic" || r === "gog" ? M`
            <details class="gf-advanced">
              <summary>Advanced: Manual Cookie Header</summary>
              <div style="margin-top:10px">
                ${Y(e, n, "Paste Cookie header...")}
              </div>
            </details>
          ` : P}
      ${e.info ? M`<div class="gf-banner info">${K("Info", "accent")} <span>${e.info}</span></div>` : P}
      ${e.error ? M`<div class="gf-banner error">${K("Error", "neg")} <span>${e.error}</span></div>` : P}
    </div>
  `;
	return Le({
		open: e.open,
		title: `Connect ${e.label}`,
		onClose: n.onClose,
		body: i,
		footer: M`<button type="button" class="ha-ui-btn" @click=${n.onClose}>Close</button>`
	});
}
// panel/src/types.ts
function X() {
	return {
		open: !1,
		store: "",
		label: "",
		accountId: "default",
		accountLabel: "Primary",
		autoClaim: !0,
		method: "oauth",
		oauthCode: "",
		username: "",
		password: "",
		guardCode: "",
		cookie: "",
		showAdvancedCookie: !1,
		busy: !1,
		error: "",
		info: "",
		steamQrUrl: "",
		steamQrImage: "",
		steamClientId: "",
		steamRequestId: "",
		steamId: "",
		steamNeedGuard: !1
	};
}
// \0@oxc-project+runtime@0.161.0/helpers/esm/decorate.js
function Z(e, t, n, r) {
	var i = arguments.length, a = i < 3 ? t : r === null ? r = Object.getOwnPropertyDescriptor(t, n) : r, o;
	if (typeof Reflect == "object" && typeof Reflect.decorate == "function") a = Reflect.decorate(e, t, n, r);
	else for (var s = e.length - 1; s >= 0; s--) (o = e[s]) && (a = (i < 3 ? o(a) : i > 3 ? o(t, n, a) : o(t, n)) || a);
	return i > 3 && a && Object.defineProperty(t, n, a), a;
}
// panel/src/index.ts
var Q, tt = M`
  <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <path d="M7.97 16L5 19c-.74.74-2 .22-2-.83V10c0-3.31 2.69-6 6-6h6c3.31 0 6 2.69 6 6v8.17c0 1.05-1.26 1.57-2 .83l-2.97-3H7.97zM7 9v2h2v2h2v-2h2V9h-2V7H9v2H7zm9.5 1a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3zm2-2a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3z"/>
  </svg>
`, $ = (Q = class extends V {
	constructor(...e) {
		super(...e), this.narrow = !1, this._tab = "overview", this._status = null, this._activeStore = "all", this._busy = !1, this._loading = !0, this._message = "", this._auth = X(), this._cfgSubTab = "settings", this._cfgState = { values: {} }, this._aboutState = {
			subTab: "overview",
			readmeSectionId: W.readmeSections?.[0]?.id || ""
		}, this._pollTimer = null;
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._stopPolling();
	}
	willUpdate(e) {
		e.has("hass") && this.hass && !this._status && !this._busy && this._loadStatus();
	}
	_stopPolling() {
		this._pollTimer !== null && (window.clearInterval(this._pollTimer), this._pollTimer = null);
	}
	async _api(e, t = "GET", n) {
		return this.hass?.callApi ? this.hass.callApi(t, e.replace(/^\/api\//, ""), n) : null;
	}
	async _loadStatus() {
		this._loading = !this._status;
		try {
			this._status = await this._api("/api/gamesfree/status");
		} catch (e) {
			this._message = `Failed to load status: ${e?.message || e}`;
		} finally {
			this._loading = !1;
		}
	}
	async _claim(e = null) {
		this._busy = !0, this._message = e ? `Claiming free games on ${e}...` : "Claiming all free games...";
		try {
			let t = (await this._api("/api/gamesfree/claim", "POST", e ? { store: e } : {}))?.results || [], n = t.filter((e) => e.success).length;
			this._message = t.length ? `Processed ${t.length} offer(s): ${n} claimed.` : "No unclaimed offers found.", await this._loadStatus();
		} catch (e) {
			this._message = `Claim failed: ${e?.message || e}`;
		} finally {
			this._busy = !1;
		}
	}
	async _toggleAutoClaim(e, t, n = "default") {
		this._busy = !0;
		try {
			await this._api("/api/gamesfree/auto_claim", "POST", {
				store: e,
				account_id: n,
				enabled: t
			}), await this._loadStatus();
		} catch (e) {
			this._message = `Update failed: ${e?.message || e}`;
		} finally {
			this._busy = !1;
		}
	}
	async _removeAccount(e, t) {
		this._busy = !0;
		try {
			await this._api("/api/gamesfree/account/remove", "POST", {
				store: e,
				account_id: t
			}), this._message = `Disconnected account ${t} from ${e}.`, await this._loadStatus();
		} catch (e) {
			this._message = `Disconnect failed: ${e?.message || e}`;
		} finally {
			this._busy = !1;
		}
	}
	async _migrateAddon() {
		this._busy = !0, this._message = "Migrating legacy epicgamesfree add-on...";
		try {
			let e = await this._api("/api/gamesfree/migrate", "POST", {});
			this._message = e?.imported ? `Migrated from ${e.slug || "legacy add-on"}.` : "No legacy add-on data found.", await this._loadStatus();
		} catch (e) {
			this._message = `Migration failed: ${e?.message || e}`;
		} finally {
			this._busy = !1;
		}
	}
	_openAuthModal(e, t = "default", n = "Primary") {
		this._stopPolling();
		let r = e.store, i = r === "steam" ? "qr" : r === "unreal" ? this._status?.epic_configured ? "epic_link" : "oauth" : r === "prime" ? "credentials" : "oauth";
		this._auth = {
			...X(),
			open: !0,
			store: r,
			label: e.label || r,
			accountId: t,
			accountLabel: n,
			autoClaim: e.auto_claim ?? !0,
			method: i
		}, r === "steam" && i === "qr" && this._startSteamQr();
	}
	_closeAuthModal() {
		this._stopPolling(), this._auth = X();
	}
	async _submitAuthPayload(e) {
		this._auth = {
			...this._auth,
			busy: !0,
			error: "",
			info: ""
		};
		try {
			let t = await this._api("/api/gamesfree/auth", "POST", {
				store: this._auth.store,
				account_id: this._auth.accountId || "default",
				account_label: this._auth.accountLabel || "Primary",
				auto_claim: this._auth.autoClaim,
				...e
			});
			if (t?.authenticated) {
				this._message = `${this._auth.label} connected successfully.`, this._closeAuthModal(), await this._loadStatus();
				return;
			}
			this._auth = {
				...this._auth,
				busy: !1,
				error: t?.error || "Authentication failed. Please check your credentials and try again."
			};
		} catch (e) {
			this._auth = {
				...this._auth,
				busy: !1,
				error: e?.message || String(e)
			};
		}
	}
	async _startSteamQr() {
		this._stopPolling(), this._auth = {
			...this._auth,
			busy: !0,
			error: "",
			info: "Starting Steam QR session..."
		};
		try {
			let e = await this._api("/api/gamesfree/auth/steam/qr", "POST", {});
			if (!e?.client_id || !e?.request_id) {
				this._auth = {
					...this._auth,
					busy: !1,
					info: "",
					error: e?.error || "Failed to start Steam QR."
				};
				return;
			}
			this._auth = {
				...this._auth,
				busy: !1,
				info: "Waiting for confirmation in Steam Mobile App...",
				steamClientId: e.client_id,
				steamRequestId: e.request_id,
				steamQrUrl: e.challenge_url || "",
				steamQrImage: e.qr_svg_data_uri || ""
			}, this._startSteamPoll();
		} catch (e) {
			this._auth = {
				...this._auth,
				busy: !1,
				info: "",
				error: `Steam QR failed: ${e?.message || e}`
			};
		}
	}
	_startSteamPoll() {
		this._stopPolling(), this._pollTimer = window.setInterval(() => {
			this._pollSteamOnce();
		}, 2500);
	}
	async _pollSteamOnce() {
		if (!this._auth.open || !this._auth.steamClientId || !this._auth.steamRequestId) this._stopPolling();
		else try {
			let e = await this._api("/api/gamesfree/auth/steam/poll", "POST", {
				client_id: this._auth.steamClientId,
				request_id: this._auth.steamRequestId,
				account_id: this._auth.accountId || "default",
				account_label: this._auth.accountLabel || "Primary",
				auto_claim: this._auth.autoClaim
			});
			e?.status === "complete" ? (this._stopPolling(), this._message = e.authenticated ? `Steam connected (${e.username || "Primary"}).` : "Steam session saved; verification pending.", this._closeAuthModal(), await this._loadStatus()) : e?.status === "expired" && (this._stopPolling(), this._auth = {
				...this._auth,
				info: "",
				error: "QR session expired. Click Refresh QR to try again."
			});
		} catch {}
	}
	async _startSteamCredentials() {
		this._auth = {
			...this._auth,
			busy: !0,
			error: "",
			info: "Signing in to Steam..."
		};
		try {
			let e = await this._api("/api/gamesfree/auth/steam/credentials", "POST", {
				username: this._auth.username,
				password: this._auth.password
			});
			if (!e?.client_id || !e?.request_id) {
				this._auth = {
					...this._auth,
					busy: !1,
					info: "",
					error: e?.error || "Steam login failed."
				};
				return;
			}
			this._auth = {
				...this._auth,
				busy: !1,
				steamClientId: e.client_id,
				steamRequestId: e.request_id,
				steamId: e.steam_id || "",
				steamNeedGuard: !0,
				info: "Enter your Steam Guard / Email 2FA code or approve in the Steam Mobile App."
			}, this._startSteamPoll();
		} catch (e) {
			this._auth = {
				...this._auth,
				busy: !1,
				info: "",
				error: e?.message || String(e)
			};
		}
	}
	async _submitSteamGuard() {
		this._auth = {
			...this._auth,
			busy: !0,
			error: "",
			info: "Verifying Steam Guard code..."
		};
		try {
			let e = await this._api("/api/gamesfree/auth/steam/credentials", "POST", {
				client_id: this._auth.steamClientId,
				steam_id: this._auth.steamId,
				guard_code: this._auth.guardCode
			});
			if (!e?.submitted) {
				this._auth = {
					...this._auth,
					busy: !1,
					info: "",
					error: e?.error || "Invalid Steam Guard code."
				};
				return;
			}
			this._auth = {
				...this._auth,
				busy: !1,
				info: "Code accepted, completing login..."
			}, await this._pollSteamOnce();
		} catch (e) {
			this._auth = {
				...this._auth,
				busy: !1,
				info: "",
				error: e?.message || String(e)
			};
		}
	}
	async _openConfig() {
		if (this._tab = "config", !this._cfgState.entries && this.hass) {
			let e = await We(this.hass, W.domain);
			this._cfgState = {
				...this._cfgState,
				...e
			};
		}
		if (!this._aboutState.issues && !this._aboutState.issuesLoading && W.githubRepo) {
			this._aboutState = {
				...this._aboutState,
				issuesLoading: !0
			};
			try {
				let e = await ze(W.githubRepo);
				this._aboutState = {
					...this._aboutState,
					issues: e,
					issuesLoading: !1
				};
			} catch (e) {
				this._aboutState = {
					...this._aboutState,
					issuesLoading: !1,
					issuesError: e?.message || String(e)
				};
			}
		}
	}
	_renderOverview() {
		if (this._loading) return Fe(4, 110);
		let e = this._status?.stores || [], t = (this._status?.offers || []).filter((e) => !e.claimed).length, n = e.filter((e) => e.authenticated).length;
		return M`
      ${q({
			eyebrow: "Free Games Overview",
			value: `${t} Free Game${t === 1 ? "" : "s"} Available`,
			subtitle: `${n} of ${e.length} stores authenticated · Schedule: ${this._status?.cron_schedule || "10 17 * * 4"}`,
			badge: K(this._status?.auto_claim ? "Auto-Claim ON" : "Manual", this._status?.auto_claim ? "pos" : "neutral"),
			actions: M`
          <button class="ha-ui-btn primary" ?disabled=${this._busy} @click=${() => void this._claim(null)}>
            Claim All Free Games
          </button>
          <button class="ha-ui-btn" ?disabled=${this._busy} @click=${() => void this._loadStatus()}>
            Refresh
          </button>
          ${this._status?.legacy_addon_detected ? M`<button class="ha-ui-btn" ?disabled=${this._busy} @click=${() => void this._migrateAddon()}>Migrate Legacy Add-on</button>` : P}
        `
		})}
      <div class="gf-grid" style="margin-top:16px">
        ${e.map((e) => M`
          <div class="ha-ui-card gf-card">
            <div class="gf-card-head">
              <h3 class="gf-card-title">${e.label || e.store}</h3>
              ${K(e.authenticated ? "Connected" : "Setup Required", e.authenticated ? "pos" : "warn")}
            </div>
            <p class="ha-ui-muted">${e.unclaimed_count ?? 0} available · ${e.claimed_count ?? 0} claimed</p>
            <div class="gf-actions">
              <button class="ha-ui-btn primary" @click=${() => this._openAuthModal(e)}>
                ${e.authenticated ? "Manage Account" : "Connect Account"}
              </button>
              <button class="ha-ui-btn" ?disabled=${this._busy} @click=${() => void this._claim(e.store)}>
                Claim
              </button>
            </div>
          </div>
        `)}
      </div>
    `;
	}
	_renderOffers() {
		let e = this._status?.offers || [], t = ["all", ...new Set(e.map((e) => e.store))], n = e.filter((e) => this._activeStore === "all" || e.store === this._activeStore);
		return M`
      <div class="gf-pill-row">
        ${t.map((e) => M`
            <button
              class="gf-pill ${this._activeStore === e ? "active" : ""}"
              @click=${() => {
			this._activeStore = e;
		}}
            >
              ${e === "all" ? "All Stores" : this._status?.store_labels?.[e] || e}
            </button>
          `)}
      </div>
      ${n.length === 0 ? J({
			title: "No free offers currently tracked",
			subtitle: "Press Refresh to fetch the latest free games across your enabled stores.",
			actionLabel: "Refresh Offers",
			onAction: () => void this._loadStatus()
		}) : M`
            <div class="gf-grid">
              ${n.map((e) => M`
                  <div class="ha-ui-card gf-card">
                    <div class="gf-card-head">
                      <strong>${e.title}</strong>
                      ${K(e.claimed ? "Claimed" : "Available", e.claimed ? "pos" : "accent")}
                    </div>
                    <span class="ha-ui-muted">${this._status?.store_labels?.[e.store] || e.store}</span>
                    ${e.url ? M`<a class="gf-link" href=${e.url} target="_blank" rel="noopener noreferrer">Open Store Page ↗</a>` : P}
                  </div>
                `)}
            </div>
          `}
    `;
	}
	_renderStores() {
		return M`
      <div class="gf-grid">
        ${(this._status?.stores || []).map((e) => M`
            <div class="ha-ui-card gf-card">
              <div class="gf-card-head">
                <h3 class="gf-card-title">${e.label || e.store}</h3>
                ${K(e.authenticated ? "Authenticated" : "Setup Required", e.authenticated ? "pos" : "warn")}
              </div>
              <div class="gf-acct-list">
                ${(e.accounts || []).map((t) => M`
                    <div class="gf-acct-row">
                      <span><strong>${t.label}</strong> (${t.claimed_count} claimed)</span>
                      <div class="gf-actions">
                        ${K(t.authenticated ? "OK" : t.has_credentials ? "Expired" : "Unconfigured", t.authenticated ? "pos" : "warn")}
                        <button
                          class="ha-ui-btn"
                          ?disabled=${this._busy}
                          @click=${() => void this._toggleAutoClaim(e.store, !t.auto_claim, t.account_id)}
                        >
                          Auto: ${t.auto_claim ? "ON" : "OFF"}
                        </button>
                        ${t.has_credentials ? M`<button class="ha-ui-btn" ?disabled=${this._busy} @click=${() => void this._removeAccount(e.store, t.account_id)}>Disconnect</button>` : P}
                      </div>
                    </div>
                  `)}
              </div>
              <div class="gf-actions">
                <button class="ha-ui-btn primary" @click=${() => this._openAuthModal(e)}>
                  ${e.authenticated ? "+ Add / Reconnect Account" : "Connect Account"}
                </button>
                <button class="ha-ui-btn" ?disabled=${this._busy} @click=${() => void this._claim(e.store)}>
                  Claim Store
                </button>
              </div>
            </div>
          `)}
      </div>
    `;
	}
	_renderConfigAndAbout() {
		return M`
      <div class="ha-subtabs">
        <button class="ha-subtab ${this._cfgSubTab === "settings" ? "active" : ""}" @click=${() => {
			this._cfgSubTab = "settings";
		}}>
          Integration Settings
        </button>
        <button class="ha-subtab ${this._cfgSubTab === "about" ? "active" : ""}" @click=${() => {
			this._cfgSubTab = "about";
		}}>
          About & Docs
        </button>
      </div>
      ${this._cfgSubTab === "settings" ? qe(W.domain, this._cfgState, (e, t) => {
			this._cfgState = {
				...this._cfgState,
				values: {
					...this._cfgState.values,
					[e]: t
				}
			};
		}, () => {
			let e = this._cfgState.flow?.flow_id;
			e && this.hass && (this._cfgState = {
				...this._cfgState,
				saving: !0,
				error: ""
			}, Ge(this.hass, e, this._cfgState.values).then((e) => {
				this._cfgState = {
					...this._cfgState,
					flow: e,
					saving: !1,
					savedMsg: e.type === "create_entry" ? "Settings saved." : ""
				}, this._loadStatus();
			}).catch((e) => {
				this._cfgState = {
					...this._cfgState,
					saving: !1,
					error: e?.message || String(e)
				};
			}));
		}, (e) => {
			this.hass && We(this.hass, W.domain, e).then((e) => {
				this._cfgState = {
					...this._cfgState,
					...e
				};
			});
		}) : Be(W, this._aboutState, (e) => {
			this._aboutState = {
				...this._aboutState,
				...e
			};
		}, () => {
			W.githubRepo && (this._aboutState = {
				...this._aboutState,
				issuesLoading: !0
			}, ze(W.githubRepo).then((e) => {
				this._aboutState = {
					...this._aboutState,
					issues: e,
					issuesLoading: !1
				};
			}));
		})}
    `;
	}
	render() {
		return M`
      ${Oe({
			host: this,
			title: W.title,
			icon: tt,
			actions: M`
          <button class="ha-ui-btn ha-desktop-action" ?disabled=${this._busy} @click=${() => void this._loadStatus()}>
            Refresh
          </button>
          <button class="ha-ui-btn primary ha-desktop-action" ?disabled=${this._busy} @click=${() => void this._claim(null)}>
            Claim All
          </button>
        `
		})}
      <main class="ha-main">
        ${this._message ? M`<div class="gf-toast">${this._message}</div>` : P}
        ${this._tab === "overview" ? this._renderOverview() : P}
        ${this._tab === "offers" ? this._renderOffers() : P}
        ${this._tab === "stores" ? this._renderStores() : P}
        ${this._tab === "config" ? this._renderConfigAndAbout() : P}
      </main>
      ${ke([
			{
				id: "overview",
				label: "Overview"
			},
			{
				id: "offers",
				label: "Offers"
			},
			{
				id: "stores",
				label: "Stores"
			}
		], this._tab, (e) => {
			this._tab = e;
		}, "GamesFree navigation", {
			active: this._tab === "config",
			label: "Settings & About",
			onClick: () => void this._openConfig()
		})}
      ${et(this._auth, this._status, {
			onUpdate: (e) => {
				this._auth = {
					...this._auth,
					...e
				};
			},
			onClose: () => this._closeAuthModal(),
			onSubmitOAuth: () => void this._submitAuthPayload({ oauth_code: this._auth.oauthCode }),
			onLinkEpic: () => void this._submitAuthPayload({ use_epic_account: !0 }),
			onSteamQrStart: () => void this._startSteamQr(),
			onSteamCredentials: () => void this._startSteamCredentials(),
			onSteamGuardSubmit: () => void this._submitSteamGuard(),
			onSteamOnlineImport: () => void this._submitAuthPayload({ steam_online: !0 }),
			onSubmitPrime: () => void this._submitAuthPayload({ credentials: {
				email: this._auth.username,
				username: this._auth.username,
				password: this._auth.password,
				otp: this._auth.guardCode
			} }),
			onSubmitCookie: () => void this._submitAuthPayload({ credentials: { cookie: this._auth.cookie } }),
			onOpenSettings: () => {
				this._closeAuthModal(), this._openConfig();
			}
		})}
    `;
	}
}, Q.styles = [
	Ye,
	Te,
	Pe,
	Ue,
	Re,
	o`
      .gf-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(270px, 1fr));
        gap: 14px;
      }
      .gf-card {
        display: flex;
        flex-direction: column;
        gap: 10px;
      }
      .gf-card-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
      }
      .gf-card-title {
        margin: 0;
        font-size: 1rem;
        font-weight: 700;
      }
      .gf-pill-row {
        display: flex;
        gap: 6px;
        flex-wrap: wrap;
        margin-bottom: 12px;
      }
      .gf-pill {
        padding: 6px 12px;
        border-radius: 999px;
        font: inherit;
        font-size: 0.78rem;
        font-weight: 600;
        color: var(--muted);
        background: var(--ha-ui-glass-bg, var(--surface-2));
        border: 1px solid var(--ha-ui-glass-border, var(--border));
        cursor: pointer;
        transition: all 160ms var(--ha-ui-spring);
      }
      .gf-pill.active {
        background: var(--accent);
        color: var(--accent-fg, #fff);
        border-color: transparent;
      }
      .gf-actions {
        display: flex;
        gap: 8px;
        flex-wrap: wrap;
        align-items: center;
      }
      .gf-actions-center {
        display: flex;
        gap: 8px;
        justify-content: center;
        flex-wrap: wrap;
      }
      .gf-acct-list {
        display: flex;
        flex-direction: column;
        gap: 8px;
        padding: 8px 0;
        border-top: 1px solid var(--border);
      }
      .gf-acct-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        flex-wrap: wrap;
        font-size: 0.84rem;
      }
      .gf-modal-content {
        display: flex;
        flex-direction: column;
        gap: 12px;
      }
      .gf-meta-grid {
        display: flex;
        flex-direction: column;
        gap: 8px;
        padding: 10px 12px;
        border-radius: 10px;
        background: var(--surface-2);
      }
      .gf-check-row {
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: 0.84rem;
        cursor: pointer;
      }
      .gf-step-box {
        display: flex;
        gap: 10px;
        align-items: flex-start;
        padding: 10px 12px;
        border-radius: 10px;
        border: 1px solid var(--border);
        background: var(--surface-2);
      }
      .gf-step-num {
        font-size: 0.72rem;
        font-weight: 700;
        text-transform: uppercase;
        padding: 3px 8px;
        border-radius: 999px;
        background: var(--accent);
        color: var(--accent-fg, #fff);
        white-space: nowrap;
      }
      .gf-step-body {
        display: flex;
        flex-direction: column;
        gap: 8px;
        flex: 1;
        min-width: 0;
      }
      .gf-qr-wrap {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 10px;
        padding: 10px 0;
      }
      .gf-qr-card {
        background: #ffffff;
        padding: 12px;
        border-radius: 14px;
        box-shadow: 0 6px 20px rgba(0, 0, 0, 0.18);
      }
      .gf-qr-img {
        width: 196px;
        height: 196px;
        display: block;
      }
      .gf-banner {
        padding: 10px 12px;
        border-radius: 10px;
        font-size: 0.84rem;
        display: flex;
        flex-direction: column;
        gap: 4px;
        background: var(--surface-2);
        border: 1px solid var(--border);
      }
      .gf-banner.error {
        border-color: var(--neg);
      }
      .gf-banner.warn {
        border-color: var(--warn);
      }
      .gf-advanced {
        font-size: 0.82rem;
        color: var(--muted);
        cursor: pointer;
      }
      .gf-link {
        color: var(--accent);
        text-decoration: none;
        font-weight: 600;
        font-size: 0.84rem;
      }
      .gf-toast {
        margin-bottom: 12px;
        padding: 10px 14px;
        border-radius: 12px;
        background: var(--ha-ui-glass-bg, var(--surface));
        border: 1px solid var(--ha-ui-glass-border, var(--border));
        font-size: 0.86rem;
      }
    `
], Q);
Z([H({ attribute: !1 })], $.prototype, "hass", void 0), Z([H({ type: Boolean })], $.prototype, "narrow", void 0), Z([U()], $.prototype, "_tab", void 0), Z([U()], $.prototype, "_status", void 0), Z([U()], $.prototype, "_activeStore", void 0), Z([U()], $.prototype, "_busy", void 0), Z([U()], $.prototype, "_loading", void 0), Z([U()], $.prototype, "_message", void 0), Z([U()], $.prototype, "_auth", void 0), Z([U()], $.prototype, "_cfgSubTab", void 0), Z([U()], $.prototype, "_cfgState", void 0), Z([U()], $.prototype, "_aboutState", void 0), $ = Z([Se("gamesfree-panel")], $);
export { $ as GamesFreePanel };
