/**
 * @license
 * Copyright 2019 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var G=globalThis,Z=G.ShadowRoot&&(G.ShadyCSS===void 0||G.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,ve=Symbol(),Ue=new WeakMap,z=class{constructor(e,t,i){if(this._$cssResult$=!0,i!==ve)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=e,this.t=t}get styleSheet(){let e=this.o,t=this.t;if(Z&&e===void 0){let i=t!==void 0&&t.length===1;i&&(e=Ue.get(t)),e===void 0&&((this.o=e=new CSSStyleSheet).replaceSync(this.cssText),i&&Ue.set(t,e))}return e}toString(){return this.cssText}},Me=r=>new z(typeof r=="string"?r:r+"",void 0,ve),T=(r,...e)=>{let t=r.length===1?r[0]:e.reduce((i,a,s)=>i+(n=>{if(n._$cssResult$===!0)return n.cssText;if(typeof n=="number")return n;throw Error("Value passed to 'css' function must be a 'css' function result: "+n+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(a)+r[s+1],r[0]);return new z(t,r,ve)},Ve=(r,e)=>{if(Z)r.adoptedStyleSheets=e.map(t=>t instanceof CSSStyleSheet?t:t.styleSheet);else for(let t of e){let i=document.createElement("style"),a=G.litNonce;a!==void 0&&i.setAttribute("nonce",a),i.textContent=t.cssText,r.appendChild(i)}},ge=Z?r=>r:r=>r instanceof CSSStyleSheet?(e=>{let t="";for(let i of e.cssRules)t+=i.cssText;return Me(t)})(r):r;/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var{is:Lt,defineProperty:zt,getOwnPropertyDescriptor:Ut,getOwnPropertyNames:Mt,getOwnPropertySymbols:Vt,getPrototypeOf:It}=Object,J=globalThis,Ie=J.trustedTypes,Ht=Ie?Ie.emptyScript:"",Wt=J.reactiveElementPolyfillSupport,U=(r,e)=>r,be={toAttribute(r,e){switch(e){case Boolean:r=r?Ht:null;break;case Object:case Array:r=r==null?r:JSON.stringify(r)}return r},fromAttribute(r,e){let t=r;switch(e){case Boolean:t=r!==null;break;case Number:t=r===null?null:Number(r);break;case Object:case Array:try{t=JSON.parse(r)}catch{t=null}}return t}},We=(r,e)=>!Lt(r,e),He={attribute:!0,type:String,converter:be,reflect:!1,useDefault:!1,hasChanged:We};Symbol.metadata??=Symbol("metadata"),J.litPropertyMetadata??=new WeakMap;var g=class extends HTMLElement{static addInitializer(e){this._$Ei(),(this.l??=[]).push(e)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(e,t=He){if(t.state&&(t.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(e)&&((t=Object.create(t)).wrapped=!0),this.elementProperties.set(e,t),!t.noAccessor){let i=Symbol(),a=this.getPropertyDescriptor(e,i,t);a!==void 0&&zt(this.prototype,e,a)}}static getPropertyDescriptor(e,t,i){let{get:a,set:s}=Ut(this.prototype,e)??{get(){return this[t]},set(n){this[t]=n}};return{get:a,set(n){let l=a?.call(this);s?.call(this,n),this.requestUpdate(e,l,i)},configurable:!0,enumerable:!0}}static getPropertyOptions(e){return this.elementProperties.get(e)??He}static _$Ei(){if(this.hasOwnProperty(U("elementProperties")))return;let e=It(this);e.finalize(),e.l!==void 0&&(this.l=[...e.l]),this.elementProperties=new Map(e.elementProperties)}static finalize(){if(this.hasOwnProperty(U("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(U("properties"))){let t=this.properties,i=[...Mt(t),...Vt(t)];for(let a of i)this.createProperty(a,t[a])}let e=this[Symbol.metadata];if(e!==null){let t=litPropertyMetadata.get(e);if(t!==void 0)for(let[i,a]of t)this.elementProperties.set(i,a)}this._$Eh=new Map;for(let[t,i]of this.elementProperties){let a=this._$Eu(t,i);a!==void 0&&this._$Eh.set(a,t)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(e){let t=[];if(Array.isArray(e)){let i=new Set(e.flat(1/0).reverse());for(let a of i)t.unshift(ge(a))}else e!==void 0&&t.push(ge(e));return t}static _$Eu(e,t){let i=t.attribute;return i===!1?void 0:typeof i=="string"?i:typeof e=="string"?e.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(e=>this.enableUpdating=e),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(e=>e(this))}addController(e){(this._$EO??=new Set).add(e),this.renderRoot!==void 0&&this.isConnected&&e.hostConnected?.()}removeController(e){this._$EO?.delete(e)}_$E_(){let e=new Map,t=this.constructor.elementProperties;for(let i of t.keys())this.hasOwnProperty(i)&&(e.set(i,this[i]),delete this[i]);e.size>0&&(this._$Ep=e)}createRenderRoot(){let e=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return Ve(e,this.constructor.elementStyles),e}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(e=>e.hostConnected?.())}enableUpdating(e){}disconnectedCallback(){this._$EO?.forEach(e=>e.hostDisconnected?.())}attributeChangedCallback(e,t,i){this._$AK(e,i)}_$ET(e,t){let i=this.constructor.elementProperties.get(e),a=this.constructor._$Eu(e,i);if(a!==void 0&&i.reflect===!0){let s=(i.converter?.toAttribute!==void 0?i.converter:be).toAttribute(t,i.type);this._$Em=e,s==null?this.removeAttribute(a):this.setAttribute(a,s),this._$Em=null}}_$AK(e,t){let i=this.constructor,a=i._$Eh.get(e);if(a!==void 0&&this._$Em!==a){let s=i.getPropertyOptions(a),n=typeof s.converter=="function"?{fromAttribute:s.converter}:s.converter?.fromAttribute!==void 0?s.converter:be;this._$Em=a;let l=n.fromAttribute(t,s.type);this[a]=l??this._$Ej?.get(a)??l,this._$Em=null}}requestUpdate(e,t,i,a=!1,s){if(e!==void 0){let n=this.constructor;if(a===!1&&(s=this[e]),i??=n.getPropertyOptions(e),!((i.hasChanged??We)(s,t)||i.useDefault&&i.reflect&&s===this._$Ej?.get(e)&&!this.hasAttribute(n._$Eu(e,i))))return;this.C(e,t,i)}this.isUpdatePending===!1&&(this._$ES=this._$EP())}C(e,t,{useDefault:i,reflect:a,wrapped:s},n){i&&!(this._$Ej??=new Map).has(e)&&(this._$Ej.set(e,n??t??this[e]),s!==!0||n!==void 0)||(this._$AL.has(e)||(this.hasUpdated||i||(t=void 0),this._$AL.set(e,t)),a===!0&&this._$Em!==e&&(this._$Eq??=new Set).add(e))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(t){Promise.reject(t)}let e=this.scheduleUpdate();return e!=null&&await e,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(let[a,s]of this._$Ep)this[a]=s;this._$Ep=void 0}let i=this.constructor.elementProperties;if(i.size>0)for(let[a,s]of i){let{wrapped:n}=s,l=this[a];n!==!0||this._$AL.has(a)||l===void 0||this.C(a,void 0,s,l)}}let e=!1,t=this._$AL;try{e=this.shouldUpdate(t),e?(this.willUpdate(t),this._$EO?.forEach(i=>i.hostUpdate?.()),this.update(t)):this._$EM()}catch(i){throw e=!1,this._$EM(),i}e&&this._$AE(t)}willUpdate(e){}_$AE(e){this._$EO?.forEach(t=>t.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(e)),this.updated(e)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(e){return!0}update(e){this._$Eq&&=this._$Eq.forEach(t=>this._$ET(t,this[t])),this._$EM()}updated(e){}firstUpdated(e){}};g.elementStyles=[],g.shadowRootOptions={mode:"open"},g[U("elementProperties")]=new Map,g[U("finalized")]=new Map,Wt?.({ReactiveElement:g}),(J.reactiveElementVersions??=[]).push("2.1.2");/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var we=globalThis,Fe=r=>r,Q=we.trustedTypes,Be=Q?Q.createPolicy("lit-html",{createHTML:r=>r}):void 0,xe="$lit$",b=`lit$${Math.random().toFixed(9).slice(2)}$`,Ae="?"+b,Ft=`<${Ae}>`,q=document,V=()=>q.createComment(""),I=r=>r===null||typeof r!="object"&&typeof r!="function",ke=Array.isArray,Xe=r=>ke(r)||typeof r?.[Symbol.iterator]=="function",$e=`[ 	
\f\r]`,M=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,Ke=/-->/g,Ge=/>/g,O=RegExp(`>|${$e}(?:([^\\s"'>=/]+)(${$e}*=${$e}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`,"g"),Ze=/'/g,Je=/"/g,Ye=/^(?:script|style|textarea|title)$/i,Ce=r=>(e,...t)=>({_$litType$:r,strings:e,values:t}),d=Ce(1),et=Ce(2),tt=Ce(3),$=Symbol.for("lit-noChange"),m=Symbol.for("lit-nothing"),Qe=new WeakMap,P=q.createTreeWalker(q,129);function it(r,e){if(!ke(r)||!r.hasOwnProperty("raw"))throw Error("invalid template strings array");return Be!==void 0?Be.createHTML(e):e}var rt=(r,e)=>{let t=r.length-1,i=[],a,s=e===2?"<svg>":e===3?"<math>":"",n=M;for(let l=0;l<t;l++){let o=r[l],c,u,h=-1,f=0;for(;f<o.length&&(n.lastIndex=f,u=n.exec(o),u!==null);)f=n.lastIndex,n===M?u[1]==="!--"?n=Ke:u[1]!==void 0?n=Ge:u[2]!==void 0?(Ye.test(u[2])&&(a=RegExp("</"+u[2],"g")),n=O):u[3]!==void 0&&(n=O):n===O?u[0]===">"?(n=a??M,h=-1):u[1]===void 0?h=-2:(h=n.lastIndex-u[2].length,c=u[1],n=u[3]===void 0?O:u[3]==='"'?Je:Ze):n===Je||n===Ze?n=O:n===Ke||n===Ge?n=M:(n=O,a=void 0);let p=n===O&&r[l+1].startsWith("/>")?" ":"";s+=n===M?o+Ft:h>=0?(i.push(c),o.slice(0,h)+xe+o.slice(h)+b+p):o+b+(h===-2?l:p)}return[it(r,s+(r[t]||"<?>")+(e===2?"</svg>":e===3?"</math>":"")),i]},H=class r{constructor({strings:e,_$litType$:t},i){let a;this.parts=[];let s=0,n=0,l=e.length-1,o=this.parts,[c,u]=rt(e,t);if(this.el=r.createElement(c,i),P.currentNode=this.el.content,t===2||t===3){let h=this.el.content.firstChild;h.replaceWith(...h.childNodes)}for(;(a=P.nextNode())!==null&&o.length<l;){if(a.nodeType===1){if(a.hasAttributes())for(let h of a.getAttributeNames())if(h.endsWith(xe)){let f=u[n++],p=a.getAttribute(h).split(b),_=/([.?@])?(.*)/.exec(f);o.push({type:1,index:s,name:_[2],strings:p,ctor:_[1]==="."?Y:_[1]==="?"?ee:_[1]==="@"?te:N}),a.removeAttribute(h)}else h.startsWith(b)&&(o.push({type:6,index:s}),a.removeAttribute(h));if(Ye.test(a.tagName)){let h=a.textContent.split(b),f=h.length-1;if(f>0){a.textContent=Q?Q.emptyScript:"";for(let p=0;p<f;p++)a.append(h[p],V()),P.nextNode(),o.push({type:2,index:++s});a.append(h[f],V())}}}else if(a.nodeType===8)if(a.data===Ae)o.push({type:2,index:s});else{let h=-1;for(;(h=a.data.indexOf(b,h+1))!==-1;)o.push({type:7,index:s}),h+=b.length-1}s++}}static createElement(e,t){let i=q.createElement("template");return i.innerHTML=e,i}};function R(r,e,t=r,i){if(e===$)return e;let a=i!==void 0?t._$Co?.[i]:t._$Cl,s=I(e)?void 0:e._$litDirective$;return a?.constructor!==s&&(a?._$AO?.(!1),s===void 0?a=void 0:(a=new s(r),a._$AT(r,t,i)),i!==void 0?(t._$Co??=[])[i]=a:t._$Cl=a),a!==void 0&&(e=R(r,a._$AS(r,e.values),a,i)),e}var X=class{constructor(e,t){this._$AV=[],this._$AN=void 0,this._$AD=e,this._$AM=t}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(e){let{el:{content:t},parts:i}=this._$AD,a=(e?.creationScope??q).importNode(t,!0);P.currentNode=a;let s=P.nextNode(),n=0,l=0,o=i[0];for(;o!==void 0;){if(n===o.index){let c;o.type===2?c=new D(s,s.nextSibling,this,e):o.type===1?c=new o.ctor(s,o.name,o.strings,this,e):o.type===6&&(c=new ie(s,this,e)),this._$AV.push(c),o=i[++l]}n!==o?.index&&(s=P.nextNode(),n++)}return P.currentNode=q,a}p(e){let t=0;for(let i of this._$AV)i!==void 0&&(i.strings!==void 0?(i._$AI(e,i,t),t+=i.strings.length-2):i._$AI(e[t])),t++}},D=class r{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(e,t,i,a){this.type=2,this._$AH=m,this._$AN=void 0,this._$AA=e,this._$AB=t,this._$AM=i,this.options=a,this._$Cv=a?.isConnected??!0}get parentNode(){let e=this._$AA.parentNode,t=this._$AM;return t!==void 0&&e?.nodeType===11&&(e=t.parentNode),e}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(e,t=this){e=R(this,e,t),I(e)?e===m||e==null||e===""?(this._$AH!==m&&this._$AR(),this._$AH=m):e!==this._$AH&&e!==$&&this._(e):e._$litType$!==void 0?this.$(e):e.nodeType!==void 0?this.T(e):Xe(e)?this.k(e):this._(e)}O(e){return this._$AA.parentNode.insertBefore(e,this._$AB)}T(e){this._$AH!==e&&(this._$AR(),this._$AH=this.O(e))}_(e){this._$AH!==m&&I(this._$AH)?this._$AA.nextSibling.data=e:this.T(q.createTextNode(e)),this._$AH=e}$(e){let{values:t,_$litType$:i}=e,a=typeof i=="number"?this._$AC(e):(i.el===void 0&&(i.el=H.createElement(it(i.h,i.h[0]),this.options)),i);if(this._$AH?._$AD===a)this._$AH.p(t);else{let s=new X(a,this),n=s.u(this.options);s.p(t),this.T(n),this._$AH=s}}_$AC(e){let t=Qe.get(e.strings);return t===void 0&&Qe.set(e.strings,t=new H(e)),t}k(e){ke(this._$AH)||(this._$AH=[],this._$AR());let t=this._$AH,i,a=0;for(let s of e)a===t.length?t.push(i=new r(this.O(V()),this.O(V()),this,this.options)):i=t[a],i._$AI(s),a++;a<t.length&&(this._$AR(i&&i._$AB.nextSibling,a),t.length=a)}_$AR(e=this._$AA.nextSibling,t){for(this._$AP?.(!1,!0,t);e!==this._$AB;){let i=Fe(e).nextSibling;Fe(e).remove(),e=i}}setConnected(e){this._$AM===void 0&&(this._$Cv=e,this._$AP?.(e))}},N=class{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(e,t,i,a,s){this.type=1,this._$AH=m,this._$AN=void 0,this.element=e,this.name=t,this._$AM=a,this.options=s,i.length>2||i[0]!==""||i[1]!==""?(this._$AH=Array(i.length-1).fill(new String),this.strings=i):this._$AH=m}_$AI(e,t=this,i,a){let s=this.strings,n=!1;if(s===void 0)e=R(this,e,t,0),n=!I(e)||e!==this._$AH&&e!==$,n&&(this._$AH=e);else{let l=e,o,c;for(e=s[0],o=0;o<s.length-1;o++)c=R(this,l[i+o],t,o),c===$&&(c=this._$AH[o]),n||=!I(c)||c!==this._$AH[o],c===m?e=m:e!==m&&(e+=(c??"")+s[o+1]),this._$AH[o]=c}n&&!a&&this.j(e)}j(e){e===m?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,e??"")}},Y=class extends N{constructor(){super(...arguments),this.type=3}j(e){this.element[this.name]=e===m?void 0:e}},ee=class extends N{constructor(){super(...arguments),this.type=4}j(e){this.element.toggleAttribute(this.name,!!e&&e!==m)}},te=class extends N{constructor(e,t,i,a,s){super(e,t,i,a,s),this.type=5}_$AI(e,t=this){if((e=R(this,e,t,0)??m)===$)return;let i=this._$AH,a=e===m&&i!==m||e.capture!==i.capture||e.once!==i.once||e.passive!==i.passive,s=e!==m&&(i===m||a);a&&this.element.removeEventListener(this.name,this,i),s&&this.element.addEventListener(this.name,this,e),this._$AH=e}handleEvent(e){typeof this._$AH=="function"?this._$AH.call(this.options?.host??this.element,e):this._$AH.handleEvent(e)}},ie=class{constructor(e,t,i){this.element=e,this.type=6,this._$AN=void 0,this._$AM=t,this.options=i}get _$AU(){return this._$AM._$AU}_$AI(e){R(this,e)}},at={M:xe,P:b,A:Ae,C:1,L:rt,R:X,D:Xe,V:R,I:D,H:N,N:ee,U:te,B:Y,F:ie},Bt=we.litHtmlPolyfillSupport;Bt?.(H,D),(we.litHtmlVersions??=[]).push("3.3.3");var st=(r,e,t)=>{let i=t?.renderBefore??e,a=i._$litPart$;if(a===void 0){let s=t?.renderBefore??null;i._$litPart$=a=new D(e.insertBefore(V(),s),s,void 0,t??{})}return a._$AI(r),a};/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var Ee=globalThis,y=class extends g{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){let e=super.createRenderRoot();return this.renderOptions.renderBefore??=e.firstChild,e}update(e){let t=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(e),this._$Do=st(t,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return $}};y._$litElement$=!0,y.finalized=!0,Ee.litElementHydrateSupport?.({LitElement:y});var Kt=Ee.litElementPolyfillSupport;Kt?.({LitElement:y});(Ee.litElementVersions??=[]).push("4.2.2");/**
 * @license
 * Copyright 2022 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 *//**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var nt={ATTRIBUTE:1,CHILD:2,PROPERTY:3,BOOLEAN_ATTRIBUTE:4,EVENT:5,ELEMENT:6},ot=r=>(...e)=>({_$litDirective$:r,values:e}),re=class{constructor(e){}get _$AU(){return this._$AM._$AU}_$AT(e,t,i){this._$Ct=e,this._$AM=t,this._$Ci=i}_$AS(e,t){return this.update(e,t)}update(e,t){return this.render(...t)}};/**
 * @license
 * Copyright 2020 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var{I:Gt}=at,lt=r=>r;var ct=()=>document.createComment(""),L=(r,e,t)=>{let i=r._$AA.parentNode,a=e===void 0?r._$AB:e._$AA;if(t===void 0){let s=i.insertBefore(ct(),a),n=i.insertBefore(ct(),a);t=new Gt(s,n,r,r.options)}else{let s=t._$AB.nextSibling,n=t._$AM,l=n!==r;if(l){let o;t._$AQ?.(r),t._$AM=r,t._$AP!==void 0&&(o=r._$AU)!==n._$AU&&t._$AP(o)}if(s!==a||l){let o=t._$AA;for(;o!==s;){let c=lt(o).nextSibling;lt(i).insertBefore(o,a),o=c}}}return t},k=(r,e,t=r)=>(r._$AI(e,t),r),Zt={},dt=(r,e=Zt)=>r._$AH=e,ht=r=>r._$AH,ae=r=>{r._$AR(),r._$AA.remove()};/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var ut=(r,e,t)=>{let i=new Map;for(let a=e;a<=t;a++)i.set(r[a],a);return i},Se=ot(class extends re{constructor(r){if(super(r),r.type!==nt.CHILD)throw Error("repeat() can only be used in text expressions")}dt(r,e,t){let i;t===void 0?t=e:e!==void 0&&(i=e);let a=[],s=[],n=0;for(let l of r)a[n]=i?i(l,n):n,s[n]=t(l,n),n++;return{values:s,keys:a}}render(r,e,t){return this.dt(r,e,t).values}update(r,[e,t,i]){let a=ht(r),{values:s,keys:n}=this.dt(e,t,i);if(!Array.isArray(a))return this.ut=n,s;let l=this.ut??=[],o=[],c,u,h=0,f=a.length-1,p=0,_=s.length-1;for(;h<=f&&p<=_;)if(a[h]===null)h++;else if(a[f]===null)f--;else if(l[h]===n[p])o[p]=k(a[h],s[p]),h++,p++;else if(l[f]===n[_])o[_]=k(a[f],s[_]),f--,_--;else if(l[h]===n[_])o[_]=k(a[h],s[_]),L(r,o[_+1],a[h]),h++,_--;else if(l[f]===n[p])o[p]=k(a[f],s[p]),L(r,a[h],a[f]),f--,p++;else if(c===void 0&&(c=ut(n,p,_),u=ut(l,h,f)),c.has(l[h]))if(c.has(l[f])){let v=u.get(n[p]),ye=v!==void 0?a[v]:null;if(ye===null){let ze=L(r,a[h]);k(ze,s[p]),o[p]=ze}else o[p]=k(ye,s[p]),L(r,a[h],ye),a[v]=null;p++}else ae(a[f]),f--;else ae(a[h]),h++;for(;p<=_;){let v=L(r,o[_+1]);k(v,s[p]),o[p++]=v}for(;h<=f;){let v=a[h++];v!==null&&ae(v)}return this.ut=n,dt(r,o),$}});/**
 * @license
 * Copyright 2020 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var ft=Symbol.for(""),Jt=r=>{if(r?.r===ft)return r?._$litStatic$};var j=(r,...e)=>({_$litStatic$:e.reduce((t,i,a)=>t+(s=>{if(s._$litStatic$!==void 0)return s._$litStatic$;throw Error(`Value passed to 'literal' function must be a 'literal' result: ${s}. Use 'unsafeStatic' to pass non-literal values, but
            take care to ensure page security.`)})(i)+r[a+1],r[0]),r:ft}),pt=new Map,Te=r=>(e,...t)=>{let i=t.length,a,s,n=[],l=[],o,c=0,u=!1;for(;c<i;){for(o=e[c];c<i&&(s=t[c],(a=Jt(s))!==void 0);)o+=a+e[++c],u=!0;c!==i&&l.push(s),n.push(o),c++}if(c===i&&n.push(e[i]),u){let h=n.join("$$lit$$");(e=pt.get(h))===void 0&&(n.raw=n,pt.set(h,e=n)),t=l}return r(e,...t)},Oe=Te(d),Ri=Te(et),Ni=Te(tt);function W(r,e,t=!1){return typeof r!="string"||!r.trim()&&!(t&&r==="")||Array.from(r).length>e?!1:!/[\u0000-\u001f\u007f-\u009f\ud800-\udfff]/u.test(r)}var Pe=class extends Error{code="invalid_card";constructor(){super("invalid_card"),this.name="CardInputError"}},Qt=[1,2,3,4,5,6],Xt=["title","headingLevel","raised"];function mt(){throw new Pe}function C(r){(typeof r!="object"||r===null||Array.isArray(r)||Reflect.ownKeys(r).some(s=>typeof s!="string"||!Xt.includes(s)))&&mt();let e=r,t=e.title===void 0?"":e.title,i=e.headingLevel===void 0?2:e.headingLevel,a=e.raised===void 0?!1:e.raised;return(!W(t,256,!0)||typeof i!="number"||!Qt.includes(i)||typeof a!="boolean")&&mt(),Object.freeze({title:t,headingLevel:i,raised:a})}var Yt={1:j`h1`,2:j`h2`,3:j`h3`,4:j`h4`,5:j`h5`,6:j`h6`},yt="[data-vyp-ha-card-projection]";function vt(r){return r instanceof Text?r.data.trim()!=="":r instanceof Element&&(!r.matches(yt)||Array.from(r.childNodes).some(vt))}function _t(r){return r.assignedNodes({flatten:!0}).some(vt)}var se=class extends y{static properties={state:{attribute:!1,noAccessor:!0}};static styles=T`
  :host{display:block;min-width:0;}:host([hidden]){display:none;}
  .card{box-sizing:border-box;position:relative;min-width:0;margin:0;
   background:var(--vyp-ha-surface-raised,var(--ha-card-background,var(--card-background-color,#fff)));
   backdrop-filter:var(--ha-card-backdrop-filter,none);box-shadow:var(--ha-card-box-shadow,none);
   border:var(--ha-card-border-width,1px) solid var(--vyp-ha-border,var(--ha-card-border-color,var(--divider-color,#e0e0e0)));
   border-radius:var(--ha-card-border-radius,var(--ha-border-radius-lg,12px));
   color:var(--vyp-ha-text,var(--primary-text-color,#141414));overflow-wrap:anywhere;
   transition:background-color var(--vyp-ha-motion-duration,300ms) ease-out,border-color var(--vyp-ha-motion-duration,300ms) ease-out,box-shadow var(--vyp-ha-motion-duration,300ms) ease-out;}
  .card[data-raised]{border:none;box-shadow:var(--ha-card-box-shadow,0 2px 1px -1px rgba(0,0,0,.2),0 1px 1px 0 rgba(0,0,0,.14),0 1px 3px 0 rgba(0,0,0,.12));}
  .heading{display:block;margin:0;color:var(--ha-card-header-color,var(--vyp-ha-text,var(--primary-text-color,#141414)));
   font-family:var(--ha-card-header-font-family,inherit);font-size:var(--ha-card-header-font-size,var(--ha-font-size-2xl,24px));
   font-weight:var(--ha-font-weight-normal,400);letter-spacing:-.012em;line-height:var(--ha-line-height-condensed,1.2);
   padding:var(--ha-space-5,20px) var(--ha-space-4,16px) var(--ha-space-6,24px);}
  .content{padding:var(--ha-space-4,16px);}
  .heading+.content{padding-block-start:0;margin-block-start:calc(var(--ha-space-2,8px) * -1);}
  .actions{border-block-start:1px solid var(--divider-color,#e8e8e8);padding-inline:var(--ha-space-2,8px);
   padding-block:var(--vyp-ha-card-actions-padding-block,calc(var(--ha-space-2,8px) - 2px));}
  [hidden]{display:none;}
  @media(prefers-reduced-motion:reduce){.card{transition:none;}}
 `;#n=C({});#i=!1;#r=!1;#a=new MutationObserver(e=>{let t=this.querySelector(":scope > [slot=actions]"+yt);e.some(({target:i})=>i.parentNode===this||t?.contains(i))&&this.#t()});get state(){return this.#n}set state(e){let t=C(e),i=this.#n;this.#n=t,this.requestUpdate("state",i)}connectedCallback(){super.connectedCallback(),this.hasUpdated&&(this.#s(),this.#t())}disconnectedCallback(){this.#a.disconnect(),super.disconnectedCallback()}firstUpdated(){this.#s()}#s(){this.#a.observe(this,{childList:!0,characterData:!0,subtree:!0})}#t=()=>{let e=this.shadowRoot,t=_t(e.querySelector("slot:not([name])")),i=_t(e.querySelector("slot[name=actions]"));t===this.#i&&i===this.#r||(this.#i=t,this.#r=i,this.requestUpdate())};render(){let e=this.state,t=Yt[e.headingLevel];return Oe`<article class="card" part="card" ?data-raised=${e.raised} aria-labelledby=${e.title?"card-title":m}>
   ${e.title?Oe`<${t} class="heading" id="card-title" part="heading">${e.title}</${t}>`:m}
   <div class="content" part="body" ?hidden=${!this.#i}><slot @slotchange=${this.#t}></slot></div>
   <div class="actions" part="actions" ?hidden=${!this.#r}><slot name="actions" @slotchange=${this.#t}></slot></div>
  </article>`}};var F=class extends Error{code="invalid_button";constructor(){super("invalid_button"),this.name="ButtonInputError"}};function E(){throw new F}function w(r){let e=["label","variant","size","loading","loadingLabel","iconOnly","pressed"];(typeof r!="object"||r===null||Array.isArray(r)||!Object.hasOwn(r,"label")||Reflect.ownKeys(r).some(l=>typeof l!="string"||!e.includes(l)))&&E();let t=r;function i(l,o,c){let u=t[l]===void 0?c:t[l];return W(u,o,!1)||E(),u}function a(l){let o=t[l]===void 0?!1:t[l];return typeof o!="boolean"&&E(),o}function s(l,o,c){let u=t[l]===void 0?c:t[l];return(typeof u!="string"||!o.includes(u))&&E(),u}let n=t.pressed===void 0?null:t.pressed;return n!==null&&typeof n!="boolean"&&E(),Object.freeze({label:i("label",256,""),variant:s("variant",["primary","neutral","danger","success","warning","plain","outlined","filled"],"neutral"),size:s("size",["small","medium","large","extra-large"],"medium"),loading:a("loading"),loadingLabel:i("loadingLabel",512,"Working\u2026"),iconOnly:a("iconOnly"),pressed:n})}function qe(r){return r!=="button"&&r!=="submit"&&r!=="reset"&&E(),r}function Re(r){return W(r,128,!0)||E(),r}function Ne(r){return(typeof r!="string"||r.length>16384||!r.isWellFormed())&&E(),r}var gt={fromAttribute:r=>r??""},ei={fromAttribute:r=>r??"button"};function bt(r){if(typeof r!="boolean")throw new F;return r}var ne=class extends y{static formAssociated=!0;static shadowRootOptions={...y.shadowRootOptions,delegatesFocus:!0};static properties={state:{attribute:!1,noAccessor:!0},type:{converter:ei,noAccessor:!0},name:{converter:gt,noAccessor:!0},value:{converter:gt,noAccessor:!0},disabled:{type:Boolean,noAccessor:!0},formNoValidate:{attribute:"formnovalidate",type:Boolean,noAccessor:!0}};static get observedAttributes(){return[...super.observedAttributes,"form"]}static styles=T`
  :host{display:inline-block;max-width:100%;font:var(--ha-font-weight-medium,500) var(--ha-font-size-m,14px)/1 var(--vyp-ha-font-family,var(--primary-font-family,Roboto,Noto,sans-serif));}
    :host([hidden]){display:none;}
  button{--_height:var(--vyp-ha-button-height,var(--ha-button-height,var(--button-height,40px)));--_padding:var(--vyp-ha-button-padding,var(--ha-space-4,16px));
    --_fill:var(--vyp-ha-surface,transparent);--_text:var(--vyp-ha-text,var(--ha-color-on-neutral-quiet,var(--primary-text-color,#5e5e5e)));--_border:var(--vyp-ha-border,var(--wa-color-neutral-border-loud,var(--ha-color-fill-neutral-loud-resting,var(--divider-color,#5e5e5e))));
    box-sizing:border-box;display:inline-flex;align-items:center;justify-content:center;min-width:44px;min-height:max(44px,var(--_height));max-width:100%;margin:0;padding:0;border:0;border-radius:var(--vyp-ha-button-radius,var(--ha-button-border-radius,var(--ha-border-radius-pill,9999px)));font:inherit;line-height:1;cursor:pointer;background:transparent;color:var(--_text);vertical-align:middle;}
  .surface{position:relative;box-sizing:border-box;display:inline-flex;align-items:center;justify-content:center;min-width:0;min-height:var(--_height);max-width:100%;padding:0 var(--_padding);border:1px solid var(--_border);border-radius:inherit;background:var(--_fill);color:inherit;font:inherit;line-height:1;box-shadow:var(--ha-button-box-shadow,none);transition:background-color var(--vyp-ha-motion-duration,var(--ha-animation-duration-fast,150ms)) ease-out;}
  button[data-variant=primary],button[data-variant=plain],button[data-variant=outlined],button[data-variant=filled]{--_loud:var(--vyp-ha-primary,var(--ha-color-fill-primary-loud-resting,var(--primary-color,#0075b5)));--_loud-hover:var(--ha-color-fill-primary-loud-hover,var(--_loud));--_loud-active:var(--ha-color-fill-primary-loud-active,var(--_loud));--_on-loud:var(--vyp-ha-on-accent,var(--ha-color-on-primary-loud,var(--text-primary-color,#fff)));--_normal:var(--vyp-ha-surface-raised,var(--ha-color-fill-primary-normal-resting,var(--secondary-background-color,#dff3fc)));--_normal-hover:var(--ha-color-fill-primary-normal-hover,var(--_normal));--_normal-active:var(--ha-color-fill-primary-normal-active,var(--_normal));--_on-normal:var(--vyp-ha-primary,var(--ha-color-on-primary-normal,var(--primary-color,#006fae)));--_quiet-active:var(--ha-color-fill-primary-quiet-active,#eff9fe);}
  button[data-variant=primary],button[data-variant=danger],button[data-variant=success],button[data-variant=warning]{--_fill:var(--_loud);--_text:var(--_on-loud);--_border:transparent;}
  button[data-variant=danger]{--_loud:var(--vyp-ha-danger,var(--ha-color-fill-danger-loud-resting,var(--error-color,#b3261e)));--_loud-hover:var(--ha-color-fill-danger-loud-hover,var(--_loud));--_loud-active:var(--ha-color-fill-danger-loud-active,var(--_loud));--_on-loud:var(--vyp-ha-on-accent,var(--ha-color-on-danger-loud,var(--text-primary-color,#fff)));}
  button[data-variant=success]{--_loud:var(--vyp-ha-success,var(--ha-color-fill-success-loud-resting,var(--success-color,#146c2e)));--_loud-hover:var(--ha-color-fill-success-loud-hover,var(--_loud));--_loud-active:var(--ha-color-fill-success-loud-active,var(--_loud));--_on-loud:var(--vyp-ha-on-accent,var(--ha-color-on-success-loud,var(--text-primary-color,#fff)));}
  button[data-variant=warning]{--_loud:var(--vyp-ha-warning,var(--ha-color-fill-warning-loud-resting,var(--warning-color,#ffcc80)));--_loud-hover:var(--ha-color-fill-warning-loud-hover,var(--_loud));--_loud-active:var(--ha-color-fill-warning-loud-active,var(--_loud));--_on-loud:var(--vyp-ha-on-warning,var(--ha-color-on-warning-loud,#241b0c));}
  button[data-variant=plain]{--_fill:transparent;--_text:var(--_on-normal);--_border:transparent;}
  button[data-variant=outlined]{--_fill:transparent;--_text:var(--vyp-ha-text,var(--vyp-ha-primary,var(--ha-color-on-primary-quiet,var(--primary-color,#0075b5))));--_border:var(--vyp-ha-border,var(--vyp-ha-primary,var(--wa-color-brand-border-loud,var(--ha-color-on-primary-normal,var(--primary-color,#0075b5)))));}
  button[data-variant=filled]{--_fill:var(--_normal);--_text:var(--vyp-ha-text,var(--_on-normal));--_border:transparent;}
  button[data-size=small]{--_height:var(--vyp-ha-button-height,var(--ha-button-height,var(--button-height,32px)));--_padding:var(--vyp-ha-button-padding,var(--ha-space-3,12px));}
  button[data-size=large]{--_height:var(--vyp-ha-button-height,var(--ha-button-height,var(--button-height,48px)));font-size:var(--ha-font-size-l,16px);}
  button[data-size=extra-large]{--_height:var(--vyp-ha-button-height,var(--ha-button-height,var(--button-height,56px)));font-size:var(--ha-font-size-l,16px);}
  button[data-leading=true] .surface{padding-inline-start:var(--ha-space-2,8px);}button[data-trailing=true] .surface{padding-inline-end:var(--ha-space-2,8px);}
  .icon{display:inline-flex;flex:none;align-items:center;justify-content:center;width:24px;height:24px;pointer-events:none;}.leading{margin-inline-end:var(--ha-space-1,4px);}.trailing{margin-inline-start:var(--ha-space-1,4px);}
  ::slotted(*){max-width:24px;max-height:24px;pointer-events:none;}
  .label{min-width:0;box-sizing:border-box;display:inline-block;padding:var(--ha-space-1,4px) 0;overflow:var(--ha-button-label-overflow,hidden);text-overflow:ellipsis;white-space:normal;overflow-wrap:anywhere;}
  button[data-icon-only] .surface{width:var(--_height);height:var(--_height);padding:0;flex:none;}
  button[data-icon-only] .icon{margin:0;}
  button[data-icon-only][data-leading=true][data-trailing=true] .surface{width:auto;min-width:var(--_height);padding:0 var(--ha-space-2,8px);}
  button[data-icon-only][data-leading=true][data-trailing=true] .leading{margin-inline-end:var(--ha-space-1,4px);}
  button:focus{outline:none;}button:focus-visible .surface{outline:var(--vyp-ha-focus-ring,var(--wa-focus-ring,solid 2px #989898));outline-offset:var(--wa-focus-ring-offset,2px);}
  @media(hover:hover){button:not(:disabled):not([aria-busy=true]):is([data-variant=primary],[data-variant=danger],[data-variant=success],[data-variant=warning]):hover{--_fill:var(--_loud-hover);}button:not(:disabled):not([aria-busy=true])[data-variant=filled]:hover{--_fill:var(--_normal-hover);}button:not(:disabled):not([aria-busy=true]):is([data-variant=outlined],[data-variant=plain]):hover{--_fill:var(--_normal);}button:not(:disabled):not([aria-busy=true])[data-variant=neutral]:hover{--_fill:var(--ha-color-fill-neutral-normal-resting,#e6e6e6);}}
  button:not(:disabled):not([aria-busy=true]):is([data-variant=primary],[data-variant=danger],[data-variant=success],[data-variant=warning]):active{--_fill:var(--_loud-active);}button:not(:disabled):not([aria-busy=true])[data-variant=filled]:active{--_fill:var(--_normal-active);}button:not(:disabled):not([aria-busy=true])[data-variant=plain]:active{--_fill:var(--_quiet-active);}button:not(:disabled):not([aria-busy=true]):is([data-variant=neutral],[data-variant=outlined]):active{--_fill:transparent;}
  button:disabled{cursor:not-allowed;--_fill:var(--ha-color-fill-disabled-loud-resting,#ccc);--_text:var(--ha-color-on-disabled-loud,#f3f3f3);--_border:transparent;}button:disabled .surface{opacity:.5;}
  button:disabled:is([data-variant=neutral],[data-variant=outlined],[data-variant=plain]){--_fill:transparent;--_text:var(--ha-color-on-disabled-quiet,#ccc);--_border:var(--ha-color-on-disabled-quiet,#ccc);}button:disabled[data-variant=filled]{--_fill:var(--ha-color-fill-disabled-normal-resting,#f3f3f3);--_text:var(--ha-color-on-disabled-normal,#ccc);}
  button:disabled[data-variant=plain]{--_border:transparent;}
  button:not(:disabled)[aria-busy=true]{cursor:wait;}button[aria-pressed=true] .surface{box-shadow:inset 0 0 0 2px currentColor;}
  button[aria-busy=true] .label,button[aria-busy=true] .icon{opacity:0;}
  .spinner{position:absolute;box-sizing:border-box;width:1em;height:1em;left:calc(50% - .5em);top:calc(50% - .5em);}
  .spinner svg{display:block;width:100%;height:100%;animation:vyp-ha-spin var(--vyp-ha-motion-duration,2s) linear infinite;}
  .spinner circle{--_circumference:calc((1em - 2px)*3.14159);cx:.5em;cy:.5em;r:calc(.5em - 1px);fill:none;stroke-width:2px;}
  .track{stroke:color-mix(in oklab,currentColor,transparent 90%);}.indicator{stroke:currentColor;stroke-linecap:round;stroke-dasharray:calc(.597*var(--_circumference)),calc(.796*var(--_circumference));stroke-dashoffset:calc(-.04*var(--_circumference));animation:vyp-ha-dash var(--vyp-ha-motion-duration,1.5s) ease-in-out infinite;}
  @keyframes vyp-ha-spin{to{transform:rotate(360deg);}}@keyframes vyp-ha-dash{0%{stroke-dasharray:calc(.008*var(--_circumference)),calc(1.194*var(--_circumference));stroke-dashoffset:0;}50%{stroke-dasharray:calc(.716*var(--_circumference)),calc(1.194*var(--_circumference));stroke-dashoffset:calc(-.278*var(--_circumference));}100%{stroke-dasharray:calc(.716*var(--_circumference)),calc(1.194*var(--_circumference));stroke-dashoffset:calc(-.987*var(--_circumference));}}
  @media(prefers-reduced-motion:reduce){.surface{transition-duration:min(var(--vyp-ha-motion-duration,1ms),1ms);}.spinner svg,.indicator{animation:none;}}
  [hidden]{display:none!important;}.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap;border:0;}
 `;#n=this.attachInternals();#i=w({label:"Action"});#r="button";#a="";#s="";#t=!1;#p=!1;#f=!1;#o=null;#l=0;#m=!1;#_=!1;#c=!1;#d=!1;#b=e=>this.#g(e,!0);connectedCallback(){if(super.connectedCallback(),this.#l++,this.#o===null){let e=document.createElement("button");e.hidden=!0,e.tabIndex=-1,e.slot="native-submitter",e.setAttribute("aria-hidden","true"),e.addEventListener("click",this.#b),this.#o=e,this.append(e)}this.#e()}disconnectedCallback(){super.disconnectedCallback(),this.#l++}attributeChangedCallback(e,t,i){if(!this.#_){try{e==="type"?qe(i??"button"):e==="name"?Re(i??""):e==="value"&&Ne(i??"")}catch(a){throw this.#_=!0,t===null?this.removeAttribute(e):this.setAttribute(e,t),this.#_=!1,a}this.#m=!0,super.attributeChangedCallback(e,t,i),this.#m=!1,e==="form"&&this.#e()}}get state(){return this.#i}set state(e){let t=w(e),i=this.#i;this.#i=t,this.#e(),this.requestUpdate("state",i)}get type(){return this.#r}set type(e){let t=qe(e);t!==this.#r&&(this.#r=t,this.#y("type",t),this.#e(),this.requestUpdate())}get name(){return this.#a}set name(e){let t=Re(e);t!==this.#a&&(this.#a=t,this.#y("name",t),this.#e())}get value(){return this.#s}set value(e){let t=Ne(e);t!==this.#s&&(this.#s=t,this.#y("value",t),this.#e())}get disabled(){return this.#t}set disabled(e){let t=bt(e);t!==this.#t&&(this.#t=t,this.toggleAttribute("disabled",t),this.#e(),this.requestUpdate())}get formNoValidate(){return this.#f}set formNoValidate(e){let t=bt(e);t!==this.#f&&(this.#f=t,this.toggleAttribute("formnovalidate",t),this.#e())}get form(){return this.#n.form}get submitter(){return this.#o}get#h(){return this.shadowRoot?.querySelector("button")??null}get#u(){return this.disabled||this.#p||this.state.loading}click(){this.#h?.click()}focus(e){this.#h?.focus(e)}blur(){this.#h?.blur()}formDisabledCallback(e){this.#p=e,this.#e(),this.requestUpdate()}formAssociatedCallback(){this.#e()}#y(e,t){!this.#m&&this.getAttribute(e)!==t&&this.setAttribute(e,t)}#e(){let e=this.#o;if(e===null)return;e.type=this.type,e.name=this.name,e.value=this.value,e.disabled=this.#u,e.formNoValidate=this.formNoValidate;let t=this.getAttribute("form");t===null?e.removeAttribute("form"):e.setAttribute("form",t);let i=this.#h;i!==null&&(i.disabled=this.disabled||this.#p)}#v=()=>{let e=a=>this.shadowRoot.querySelector("slot[name="+a+"]").assignedElements({flatten:!0}).length>0,t=e("leading"),i=e("trailing");(t!==this.#c||i!==this.#d)&&(this.#c=t,this.#d=i,this.requestUpdate())};updated(){this.#e(),this.#v()}#g(e,t=!1){if(!this.isConnected||this.#u){e.preventDefault(),e.stopImmediatePropagation();return}if(e.defaultPrevented)return;let i=this.type,a=this.form,s=this.#l,n=new CustomEvent("ha-press-request",{detail:Object.freeze({type:i}),bubbles:!0,composed:!0,cancelable:!0});if(!this.dispatchEvent(n)){e.preventDefault();return}if(t||i==="button"||a===null)return;let l=this.#o;setTimeout(()=>{e.defaultPrevented||!this.isConnected||s!==this.#l||this.#u||this.form!==a||this.type!==i||l.parentNode!==this||(i==="submit"?HTMLFormElement.prototype.requestSubmit.call(a,l):HTMLFormElement.prototype.reset.call(a))})}render(){let e=this.state;return d`<button part="button" type="button" data-variant=${e.variant} data-size=${e.size} ?data-icon-only=${e.iconOnly} data-leading=${String(this.#c)} data-trailing=${String(this.#d)}
  aria-label=${e.label} aria-busy=${String(e.loading)} aria-disabled=${String(this.#u)} aria-pressed=${e.pressed===null?m:String(e.pressed)} @click=${this.#g}>
  <span class="surface" part="surface"><span class="icon leading" aria-hidden="true" inert ?hidden=${!this.#c}><slot name="leading" @slotchange=${this.#v}></slot></span>
  <span class=${e.iconOnly?"label sr-only":"label"}>${e.label}</span>
  <span class="icon trailing" aria-hidden="true" inert ?hidden=${!this.#d}><slot name="trailing" @slotchange=${this.#v}></slot></span>
  ${e.loading?d`<span class="spinner" part="spinner" aria-hidden="true"><svg focusable="false" fill="none"><circle class="track"></circle><circle class="indicator"></circle></svg></span>`:m}</span>
 </button>${e.loading?d`<span class="sr-only" role="status">${e.loadingLabel}</span>`:m}`}};var oe=r=>r!==null&&typeof r=="object"&&!Array.isArray(r),B=r=>typeof r=="number"&&Number.isFinite(r)&&r!==-9999?r:null,$t=r=>{let e=B(r);return e!==null&&e>=0&&e<=100?e:null};function wt(r){if(!oe(r)||Object.keys(r).sort().join()!=="devices,forecast")throw Error("comfort_shape");let{devices:e,forecast:t}=r;if(e!==null&&(!Array.isArray(e)||e.length>512))throw Error("comfort_devices");if(t!==null&&!oe(t))throw Error("comfort_forecast");if(e===null&&t===null)throw Error("comfort_empty");let i=e===null?null:e.map(s=>{if(!oe(s))throw Error("comfort_device");return{alias:typeof s.alias=="string"&&s.alias.trim()&&s.alias.length<=128&&!/[\p{C}]/u.test(s.alias)?s.alias.trim():null,temperature:B(s.temperature),humidity:$t(s.humidity)}}),a=null;if(t!==null){let s=t.days??[];if(!Array.isArray(s)||s.length>14)throw Error("comfort_days");let n=[];for(let l of s){if(!oe(l))throw Error("comfort_day");if(typeof l.date!="string"||!/^\d{1,4}[-/]\d{1,2}([-/]\d{1,4})?$/.test(l.date))continue;let o=B(l.minTemp),c=B(l.maxTemp);(o!==null||c!==null)&&n.push({date:l.date,minimum:o,maximum:c})}a={temperature:B(t.currentTemp),humidity:$t(t.currentHum),days:n}}return{devices:i,forecast:a}}var S=r=>r!==null&&typeof r=="object"&&!Array.isArray(r),K=r=>Number.isInteger(r)&&r>=0&&r<=9999,xt=r=>typeof r=="number"&&Number.isFinite(r)&&r>=0,x={legacy:["entry_time_total","exit_time_total","entry_time_partial","exit_time_partial"],partitioned:["entry_time","exit_time"]},At=r=>r==="legacy"?"set_entry_exit_delays":"set_partition_delays",St=r=>r.startsWith("entry")?"entry":"exit",Tt=()=>({state:"unknown",value:null,source:null,observed_at:null,last_confirmed:null}),kt=r=>typeof r=="string"&&/^[A-Za-z0-9_-]{1,48}$/.test(r),Ct=(r,e)=>typeof r=="string"&&r.trim()&&r.length<=128&&!/[\p{C}]/u.test(r)?r.trim():e;function Et(r,e){if(!S(r))return Tt();let i=["unknown","pending","confirmed","unconfirmed","stale"].includes(r.state)?r.state:"unknown",a=["panel_configuration","alarm_partitions"].includes(r.source)?r.source:null,s=xt(r.observed_at)?r.observed_at:null;i==="confirmed"&&(s===null||e<s-60||e>=s+300?i="stale":(!K(r.value)||a===null)&&(i="unknown"));let n=r.last_confirmed;return{state:i,value:i==="confirmed"?r.value:null,source:a,observed_at:s,last_confirmed:S(n)&&K(n.value)&&xt(n.observed_at)?{value:n.value,observed_at:n.observed_at}:null}}function A(r,e){return!!r&&r.reason===null&&Array.isArray(r.actions)&&r.actions.includes(e)}function le(r,e){let t={kind:null,read:Tt(),resources:[],choices:{entry:[],exit:[]}},i=r?.panel_delays;if(!S(i)||!Object.hasOwn(x,i.kind)||!Array.isArray(i.resources)||i.resources.length>512)return t;let a={entry:[],exit:[]};if(S(r.delay_write_options))for(let l of["entry","exit"]){let o=r.delay_write_options[l];Array.isArray(o)&&o.length<=1e4&&o.every(K)&&new Set(o).size===o.length&&(a[l]=[...o].sort((c,u)=>c-u))}let s=[],n=new Set;for(let l of i.resources){if(!S(l)||l.kind!==i.kind||typeof l.reference!="string"||!/^panel_[a-f0-9]{64}$/.test(l.reference)||n.has(l.reference)||!S(l.settings)||x[i.kind].some(o=>!Object.hasOwn(l.settings,o))||i.kind==="partitioned"&&(!kt(l.partition_id)||!kt(l.mode_id)))return t;n.add(l.reference),s.push({reference:l.reference,kind:i.kind,partition_id:l.partition_id,mode_id:l.mode_id,partition_name:Ct(l.partition_name,l.partition_id),mode_label:Ct(l.mode_label,l.mode_id),settings:Object.fromEntries(x[i.kind].map(o=>[o,Et(l.settings[o],e)]))})}return i.kind==="legacy"&&s.length>1?t:{kind:i.kind,read:Et(i.read,e),resources:s,choices:a}}function je(r,e){let t=x[r.kind];return!t||t.some(i=>r.settings[i].state!=="confirmed"||!e[St(i)].includes(r.settings[i].value))?null:Object.fromEntries(t.map(i=>[i,r.settings[i].value]))}function Ot(r,e,t,i,a,s){let n=le(r,s),l=n.resources.find(c=>c.reference===e);if(!l||!x[l.kind].includes(t)||!A(r,At(l.kind))||typeof i!="string"||!n.choices[St(t)].some(c=>String(c)===i))throw Error("delay_unavailable");let o=je(l,n.choices);if(o===null||!S(a)||Object.keys(a).length!==x[l.kind].length||x[l.kind].some(c=>a[c]!==o[c]))throw Error("delay_conflict");return{action:At(l.kind),values:l.kind==="legacy"?{...o,[t]:Number(i),expected:o}:{partition_id:l.partition_id,mode_id:l.mode_id,[t]:Number(i),expected:o}}}function Pt(r,e,t,i,a){if(!A(r,e)||!S(i))return!1;let s=le(r,a);if(e==="get_entry_exit_delays")return s.read.state==="confirmed"&&(s.kind==="legacy"?Object.keys(i).length===5&&x.legacy.every(o=>i[o]===null||K(i[o]))&&Object.hasOwn(i,"write_options"):s.kind==="partitioned"&&Array.isArray(i.partitions));let n=e==="set_entry_exit_delays"?"legacy":"partitioned";if(s.kind!==n||Object.keys(i).length!==4)return!1;let l=s.resources.find(o=>n==="legacy"||o.partition_id===t.partition_id&&o.mode_id===t.mode_id);return!l||n==="partitioned"&&(i.partition_id!==t.partition_id||i.mode_id!==t.mode_id)?!1:x[n].every(o=>K(i[o])&&l.settings[o].state==="confirmed"&&l.settings[o].value===i[o])&&Object.entries(t).every(([o,c])=>o==="expected"||i[o]===c)}function ce(r){let e={requested:!0,invalid:!0,entryId:null};if(typeof r!="string"||r.length>1024)return e;let t=new URLSearchParams(r);if(![...t.keys()].length)return{requested:!1,invalid:!1,entryId:null};let i=t.getAll("config_entry_id");return i.length!==1||[...t.keys()].some(a=>a!=="config_entry_id")||!/^[A-Za-z0-9_-]{1,128}$/.test(i[0])?e:{requested:!0,invalid:!1,entryId:i[0]}}var de=class{constructor(e,t,i=()=>performance.now(),a=()=>Date.now()/1e3){this.send=e,this.changed=t,this.now=i,this.wall=a,this._clearComfort(),this.active=!0,this.selection=null,this._queuedRoute=null,this.generation=0,this.state={entries:[],selected:null,loading:!1,busy:!1,error:"",notice:""}}dispose(){this.active=!1,this.generation++,this.state.selected=null,this._queuedRoute=null,this._clearComfort()}async select(e){!this.active||this.state.busy||(this.selection=e||null,this._clearComfort(),this.state.selected=null,this.state.error="",this.state.notice="",await this.refresh())}async setRoute(e,t=!1){if(!this.active)return;let i=ce(e);this._queuedRoute=i.requested?i:null,await this.flushRoute(t)}async flushRoute(e=!1){if(!this.active||e||this.state.busy||this.state.loading||this._queuedRoute===null)return;let t=this._queuedRoute;this._queuedRoute=null,t.invalid?(await this.select(null),this.active&&(this.state.error="catalog_unavailable",this.changed())):this.selection!==t.entryId&&await this.select(t.entryId)}async refresh(){if(!this.active)return;let e=++this.generation,t=this.selection;this.state.loading=!0,this.changed();try{let i=await this.send({type:"my_verisure/management/catalog",...t?{config_entry_id:t}:{}});if(!this.active||e!==this.generation)return;if(!Array.isArray(i.entries)||(t?i.selected?.entry_id!==t:i.selected!==null))throw Error("catalog_scope");this.state.entries=i.entries,this.state.selected=i.selected,this._comfortAllowed()||this._clearComfort()}catch{this.active&&e===this.generation&&(this.state.selected=null,this._clearComfort(),this.state.error="catalog_unavailable")}finally{this.active&&e===this.generation&&(this.state.loading=!1,this.changed())}}_clearComfort(){this._comfortState="unknown",this._comfortCurrent=null,this._comfortHistory=null}_comfortAllowed(){let e=this.state.selected;return!!e&&e.reason===null&&Array.isArray(e.actions)&&e.actions.includes("get_comfort")}comfortObservation(){let e=this._comfortState==="confirmed"&&this.now()>=this._comfortCurrent.expires?"stale":this._comfortState;return{state:e,current:e==="confirmed"?this._comfortCurrent:null,last_confirmed:e==="confirmed"?null:this._comfortHistory}}async readComfort(){if(!this.active||this.state.busy||this.state.loading)return;if(!this._comfortAllowed()){this._clearComfort(),this.state.error="control_unavailable",this.changed();return}let e=this.selection;this.state.busy=!0,this.state.error="",this.state.notice="pending",this._comfortState="pending",this._comfortCurrent=null,this.changed();try{let t=await this.send({type:"call_service",domain:"my_verisure",service:"get_comfort",service_data:{config_entry_id:e},return_response:!0}),i=wt(t?.response);if(await this.refresh(),!this.active)return;if(this.selection!==e||this.state.selected?.entry_id!==e||!this._comfortAllowed()){this._clearComfort(),this.state.error="control_unavailable",this.state.notice="";return}this._comfortCurrent={data:i,observed_at:this.wall(),expires:this.now()+3e5},this._comfortHistory=this._comfortCurrent,this._comfortState="confirmed",this.state.notice="comfort_confirmed"}catch{this.active&&(this._comfortState="unconfirmed",this.state.error="comfort_unavailable",this.state.notice="",await this.refresh())}finally{this.active&&(this.state.busy=!1,this.changed())}}async execute(e,t,i){if(!this.active||this.state.busy||this.state.loading)return;let a=this.state.selected?.devices.find(s=>s.reference===e);if(!a||!a.actions.includes(t)||!ii(t,i)){this.state.error="control_unavailable",this.changed();return}this.state.busy=!0,this.state.error="",this.state.notice="pending",this.changed();try{let s=await this.send({type:"call_service",domain:"my_verisure",service:t,service_data:{device_id:a.device_id,...i},return_response:!0});if(s?.response?.outcome!=="intervention_required"&&!ti(t,i,s?.response))throw Error("unconfirmed_response");this.active&&(this.state.notice=s?.response?.outcome==="intervention_required"?"intervention_required":t==="get_sensor_modes"?"read_confirmed":"confirmed")}catch{this.active&&(this.state.error="unconfirmed",this.state.notice="")}finally{this.active&&(await this.refresh(),this.state.busy=!1,this.changed())}}panelDelays(){return le(this.state.selected,this.wall())}async readPanelDelays(){if(!(!this.active||this.state.busy||this.state.loading)){if(!A(this.state.selected,"get_entry_exit_delays")){this.state.error="control_unavailable",this.changed();return}await this._executePanelDelay("get_entry_exit_delays",{})}}async editPanelDelay(e,t,i,a){if(!this.active||this.state.busy||this.state.loading)return;let s;try{s=Ot(this.state.selected,e,t,i,a,this.wall())}catch{this.state.error="delay_refresh_required",this.changed();return}await this._executePanelDelay(s.action,s.values)}async _executePanelDelay(e,t){let i=this.selection;this.state.busy=!0,this.state.error="",this.state.notice="pending",this.changed();let a,s=!1;try{a=(await this.send({type:"call_service",domain:"my_verisure",service:e,service_data:{config_entry_id:i,...t},return_response:!0}))?.response}catch{s=!0}this.active&&(await this.refresh(),this.active&&(this.selection===i&&this.state.selected?.entry_id===i&&A(this.state.selected,e)&&!s&&a?.outcome==="intervention_required"?this.state.notice="intervention_required":!s&&this.selection===i&&this.state.selected?.entry_id===i&&Pt(this.state.selected,e,t,a,this.wall())?this.state.notice=e==="get_entry_exit_delays"?"read_confirmed":"confirmed":(this.state.error="unconfirmed",this.state.notice=""),this.state.busy=!1,this.changed()))}};function ti(r,e,t){if(!t||typeof t!="object"||Array.isArray(t))return!1;let i=Object.keys(t);return r==="rename_device"?i.length===1&&t.alias===e.alias:r==="set_device_chime"?i.length===1&&t.enabled===e.enabled:i.length!==3||!["partial_day","partial_night","total"].every(a=>Object.hasOwn(t,a))?!1:r==="get_sensor_modes"?t.total!==!1&&Object.values(t).every(a=>a===null||typeof a=="boolean"):t.total===!0&&Object.values(t).every(a=>typeof a=="boolean")&&Object.entries(e).every(([a,s])=>t[a]===s)}function ii(r,e){if(!e||typeof e!="object"||Array.isArray(e))return!1;let t=Object.keys(e);switch(r){case"rename_device":return t.length===1&&t[0]==="alias"&&typeof e.alias=="string"&&/^[a-zA-Z0-9 ]{1,11}$/.test(e.alias)&&!!e.alias.trim();case"get_sensor_modes":return t.length===0;case"set_sensor_modes":return t.length>0&&t.every(i=>["partial_day","partial_night"].includes(i)&&typeof e[i]=="boolean");case"set_device_chime":return t.length===1&&t[0]==="enabled"&&typeof e.enabled=="boolean";default:return!1}}var he="config/config_entries/flow",qt={key_rename:["key_alias","key_confirm","key_ref"],key_rename_phone:["phone_id"],key_rename_verify:["otp_code"]},Rt={management_disabled:"management_disabled",wifi_installation_unavailable:"protected_unavailable",key_rename_unavailable:"protected_unavailable",key_rename_expired:"protected_expired",key_rename_provider_blocked:"protected_paused"},De=r=>typeof r=="string"&&/^[a-zA-Z0-9_-]{1,128}$/.test(r),ue=class{constructor(e,t,i=()=>performance.now()){this.request=e,this.changed=t,this.now=i,this.active=!0,this.generation=0,this.id=null,this.deadline=0,this.state=this._empty()}_empty(){return{entryId:null,step:null,options:[],busy:!1,error:"",notice:""}}_current(e){return this.active&&e===this.generation}async _delete(e){if(De(e))try{await this.request("DELETE",he+"/"+e)}catch{}}async cancel(e=""){let t=this.id;this.generation++,this.id=null,this.state={...this._empty(),error:e},this.changed(),await this._delete(t)}async dispose(){this.active=!1,await this.cancel()}async tick(){return this.state.entryId&&this.now()>=this.deadline?(await this.cancel("protected_expired"),!0):!1}_adopt(e){if(!e||e.handler!=="my_verisure"||!De(e.flow_id)||this.id!==null&&e.flow_id!==this.id)throw Error("flow_scope");this.id=e.flow_id}async start(e){if(!this.active||this.state.entryId||typeof e!="string"||!e||e.length>128)return;let t=++this.generation;this.deadline=this.now()+3e5,this.state={...this._empty(),entryId:e,busy:!0},this.changed();try{let i=await this.request("POST",he,{handler:"my_verisure",entry_id:e});if(!this._current(t)){await this._delete(i?.flow_id);return}if(De(i?.flow_id)&&(this.id=i.flow_id),this._adopt(i),i.type==="menu"){if(i.step_id!=="installation_management"||!Array.isArray(i.menu_options)||!i.menu_options.includes("key_rename"))throw Error("flow_menu");if(i=await this.request("POST",he+"/"+this.id,{next_step_id:"key_rename"}),!this._current(t))return}this._receive(i,"open")}catch{this._current(t)&&await this.cancel("protected_unconfirmed")}finally{this._current(t)&&(this.state.busy=!1,this.changed())}}_receive(e,t){if(this._adopt(e),e.type==="abort"){let l=e.reason==="key_rename_successful"&&["key_rename","key_rename_verify"].includes(t);this.id=null,this.state={...this._empty(),notice:l?"protected_confirmed":"",error:l?"":Object.hasOwn(Rt,e.reason)?Rt[e.reason]:"protected_unconfirmed"};return}let i={open:["key_rename"],key_rename:["key_rename","key_rename_phone"],key_rename_phone:["key_rename_verify"],key_rename_verify:["key_rename_verify"]};if(e.type!=="form"||!i[t].includes(e.step_id)||!Array.isArray(e.data_schema))throw Error("flow_step");if(e.data_schema.map(l=>l.name).sort().join()!==qt[e.step_id].join())throw Error("flow_schema");let s=Object.keys(e.errors??{}).length>0;if(t===e.step_id&&!s)throw Error("flow_repeat");let n=[];if(e.step_id!=="key_rename_verify"){let l=e.step_id==="key_rename"?"key_ref":"phone_id";if(n=e.data_schema.find(c=>c.name===l).options,!Array.isArray(n)||!n.length||n.length>512)throw Error("flow_options");let o=new Set;n=n.map(c=>{if(!Array.isArray(c)||c.length!==2||!c.every(u=>typeof u=="string"&&u.length>0&&u.length<=256)||o.has(c[0]))throw Error("flow_options");if(l==="phone_id"&&!/^[•*xX…\s+-]+\d{1,4}$/.test(c[1]))throw Error("unmasked_phone");return o.add(c[0]),[c[0],c[1]]})}else if(e.data_schema[0].selector?.text?.type!=="password")throw Error("private_code_required");this.state.step=e.step_id,this.state.options=n,this.state.error=s?"protected_input_invalid":"",this.state.notice=e.step_id==="key_rename_verify"?"protected_sms_sent":""}_valid(e){if(!e||typeof e!="object"||Array.isArray(e)||Object.keys(e).sort().join()!==qt[this.state.step].join())return!1;if(this.state.step==="key_rename_verify")return typeof e.otp_code=="string"&&/^\d{6}$/.test(e.otp_code);let t=this.state.step==="key_rename"?e.key_ref:e.phone_id;return this.state.options.some(([i])=>i===t)?this.state.step!=="key_rename"||e.key_confirm===!0&&typeof e.key_alias=="string"&&e.key_alias.length<=25&&!!e.key_alias.trim():!1}async submit(e){if(!this.active||this.state.busy||!this.state.step)return;if(this.now()>=this.deadline){await this.tick();return}if(!this._valid(e)){this.state.error="protected_input_invalid",this.changed();return}let t=this.generation,i=this.state.step;this.state.busy=!0,this.state.error="",this.changed();try{let a=await this.request("POST",he+"/"+this.id,e);if(!this._current(t))return;this._receive(a,i)}catch{this._current(t)&&await this.cancel("protected_unconfirmed")}finally{this._current(t)&&(this.state.busy=!1,this.changed())}}};var pe="config/config_entries/flow",fe=r=>r!==null&&typeof r=="object"&&!Array.isArray(r),me=r=>typeof r=="string"&&/^[A-Za-z0-9_-]{1,128}$/.test(r),Nt=["wifi_confirm","wifi_passphrase","wifi_ssid"],jt={management_disabled:"management_disabled",management_unavailable:"wifi_unavailable",wifi_installation_unavailable:"wifi_unavailable",wifi_form_expired:"wifi_expired",wifi_provider_blocked:"wifi_paused",wifi_read_unconfirmed:"wifi_unconfirmed",wifi_change_unconfirmed:"wifi_unconfirmed"},ri=r=>r.replace(/[\\`*_{}\[\]()#+\-.!<>|~]/g,e=>"\\"+e),Dt=r=>typeof r=="string"&&!!r.trim()&&!/[\p{C}]/u.test(r)&&new TextEncoder().encode(r).length<=32;function ai(r){if(typeof r!="string"||r.length>256)throw Error("wifi_name");let e=r.replace(/\\([\\`*_{}\[\]()#+\-.!<>|~])/g,"$1");if(!Dt(e)||ri(e)!==r)throw Error("wifi_name");return e}var _e=class{constructor(e,t,i=()=>performance.now()){this.request=e,this.changed=t,this.now=i,this.active=!0,this.generation=0,this.id=null,this.deadline=0,this.state=this._empty()}_empty(){return{entryId:null,mode:null,step:null,busy:!1,ssid:null,error:"",notice:""}}_current(e){return this.active&&e===this.generation}async _delete(e){if(me(e))try{await this.request("DELETE",pe+"/"+e)}catch{}}async cancel(e=""){let t=this.id;this.generation++,this.id=null,this.state={...this._empty(),error:e},this.changed(),await this._delete(t)}async dispose(){this.active=!1,await this.cancel()}async tick(){return this.state.entryId&&this.now()>=this.deadline?(await this.cancel("wifi_expired"),!0):!1}_adopt(e){if(!fe(e)||e.handler!=="my_verisure"||!me(e.flow_id)||this.id!==null&&e.flow_id!==this.id)throw Error("wifi_scope");this.id=e.flow_id}async start(e,t){if(!this.active||this.state.entryId||!me(e)||!["read","change"].includes(t))return;let i=++this.generation;this.deadline=this.now()+3e5,this.state={...this._empty(),entryId:e,mode:t,busy:!0},this.changed();try{let a=await this.request("POST",pe,{handler:"my_verisure",entry_id:e});if(!this._current(i)){await this._delete(a?.flow_id);return}if(me(a?.flow_id)&&(this.id=a.flow_id),this._adopt(a),a.type==="menu"){let s=t==="read"?"wifi_status":"alarm_wifi";if(a.step_id!=="installation_management"||!Array.isArray(a.menu_options)||!a.menu_options.includes(s))throw Error("wifi_menu");if(a=await this.request("POST",pe+"/"+this.id,{next_step_id:s}),!this._current(i))return}this._receive(a,"open")}catch{this._current(i)&&await this.cancel("wifi_unconfirmed")}finally{this._current(i)&&(this.state.busy=!1,this.changed())}}_receive(e,t){if(this._adopt(e),e.type==="abort"){let a=e.reason==="reconfigure_successful"&&["alarm_wifi","reconfigure"].includes(t)&&this.state.mode==="change";this.id=null,this.state={...this._empty(),notice:a?"wifi_confirmed":"",error:a?"":Object.hasOwn(jt,e.reason)?jt[e.reason]:"wifi_unconfirmed"};return}if(e.type!=="form"||!Array.isArray(e.data_schema))throw Error("wifi_form");let i=fe(e.errors)&&Object.keys(e.errors).length>0;if(this.state.mode==="read"){if(t!=="open"||e.step_id!=="wifi_status"||e.data_schema.length||i||!fe(e.description_placeholders)||Object.keys(e.description_placeholders).join()!=="ssid")throw Error("wifi_read");this.state.ssid=ai(e.description_placeholders.ssid),this.state.step="wifi_status",this.state.notice="wifi_read_received";return}if(!["alarm_wifi","reconfigure"].includes(e.step_id)||t!=="open"&&t!==e.step_id||e.data_schema.map(a=>a.name).sort().join()!==Nt.join()||e.data_schema.find(a=>a.name==="wifi_passphrase").selector?.text?.type!=="password"||t!=="open"&&!i)throw Error("wifi_schema");this.state.step=e.step_id,this.state.error=i?"wifi_input_invalid":""}_valid(e){return fe(e)&&Object.keys(e).sort().join()===Nt.join()&&e.wifi_confirm===!0&&Dt(e.wifi_ssid)&&typeof e.wifi_passphrase=="string"&&(/^[ -~]{8,63}$/.test(e.wifi_passphrase)||/^[a-fA-F0-9]{64}$/.test(e.wifi_passphrase))}async submit(e){if(!this.active||this.state.busy||this.state.mode!=="change"||!this.state.step)return;if(this.now()>=this.deadline){await this.tick();return}if(!this._valid(e)){this.state.error="wifi_input_invalid",this.changed();return}let t=this.generation,i=this.state.step;this.state.busy=!0,this.state.error="",this.changed();try{let a=this.request("POST",pe+"/"+this.id,e);e=null;let s=await a;if(!this._current(t))return;this._receive(s,i)}catch{this._current(t)&&await this.cancel("wifi_unconfirmed")}finally{this._current(t)&&(this.state.busy=!1,this.changed())}}};customElements.get("my-verisure-card-v1")||customElements.define("my-verisure-card-v1",class extends se{});customElements.get("my-verisure-button-v1")||customElements.define("my-verisure-button-v1",class extends ne{});var si={en:{installation:"Installation",choose:"Choose an installation",refresh:"Refresh view",devices:"Devices",empty:"No physical devices are available.",alias:"Name in Verisure",save:"Save name",read:"Read participation",day:"Day mode",night:"Night mode",chime:"Contact chime",on:"Enable",off:"Disable",yes:"Enabled",no:"Disabled",unknown:"Not observed",pending:"Waiting for Verisure confirmation",confirmed:"Saved and verified",read_confirmed:"Settings read and verified",intervention_required:"Verification required. Continue through Reconfigure.",unconfirmed:"The result could not be confirmed. Check the current setting before retrying.",catalog_unavailable:"The installation view is unavailable. Refresh to try again.",control_unavailable:"This control is unavailable.",management_disabled:"Installation management is disabled. Enable it in the integration options.",stale:"The installation snapshot is stale. Wait for the next update.",capabilities_unavailable:"Current permissions are unavailable.",inventory_unavailable:"The inventory could not be resolved safely.",restricted:"No supported changes are permitted for this device.",settings:"Integration and protected settings",note:"Device names change in Verisure. Local Home Assistant names and areas are preserved.",history:"Last confirmed",source:"Source",observed:"Observed",state:"State",device_program:"Device program",panel_confirmation:"Panel command confirmation",inventory:"Inventory",unknown_state:"Unknown",stale_state:"Expired",unconfirmed_state:"Unconfirmed",pending_state:"Pending",confirmed_state:"Confirmed",title:"Installation management",comfort:"Comfort and weather",read_comfort:"Read Comfort and weather",delays:"Entry and exit times",read_delays:"Read panel times",delay_empty:"No panel time resources have been observed. Read panel times to check.",delay_refresh_required:"Read the current panel times before editing. The previous observation or its allowed choices changed.",delay_save:"Save time",delay_note:"Times are in seconds. Each change uses the confirmed baseline and a new read to verify the result.",entry_time_total:"Total entry delay",exit_time_total:"Total exit delay",entry_time_partial:"Partial entry delay",exit_time_partial:"Partial exit delay",entry_time:"Entry delay",exit_time:"Exit delay",panel_configuration:"Panel configuration",alarm_partitions:"Partition configuration",comfort_confirmed:"Comfort query received",comfort_unavailable:"Comfort could not be read. Try again explicitly when requests are available.",indoor:"Comfort sensors",outdoor:"Outdoor weather from Verisure",indoor_empty:"Verisure returned no Comfort sensors in this query.",indoor_unknown:"Verisure did not report the Comfort inventory.",weather_unknown:"No outdoor forecast was reported.",temperature:"Temperature",humidity:"Humidity",reading_unknown:"No data",comfort_sensor:"Comfort sensor",query_received:"Query received",sample_time_unknown:"Sensor measurement time was not reported.",comfort_history:"Last successful query",forecast_days:"Daily forecast",forecast_day:"Day",minimum:"Minimum",maximum:"Maximum",menu:"Open sidebar",error:"Action unavailable",keys:"Rename a key or remote",key:"Key or remote",key_alias:"New alias",key_confirm:"Save this alias in Verisure",key_continue:"Continue with this change",phone:"Verification phone",choose_private:"Choose an option",send_sms:"Send SMS",code:"Six-digit SMS code",verify:"Verify and save alias",cancel:"Close private form",protected_note:"Choose the key and confirm its new alias. This private form expires after five minutes. Closing it cannot undo a change already submitted.",protected_sms_sent:"Verisure confirmed sending the SMS. Enter the code to finish this alias change.",protected_confirmed:"Verisure confirmed the alias with a new read.",protected_input_invalid:"Check the selected option, required confirmation and field format.",protected_unconfirmed:"The operation could not be confirmed. Check the current alias before starting again. No automatic retry was made.",protected_unavailable:"Key management is unavailable for this installation.",protected_expired:"This private form expired. Start a new change after checking the current alias.",protected_paused:"Verisure paused requests. Wait before checking the alias or starting again.",wifi:"Alarm Wi-Fi",wifi_read:"Read Wi-Fi network",wifi_change:"Change Wi-Fi network",wifi_ssid:"Network name (SSID)",wifi_passphrase:"WPA2 passphrase",wifi_confirm:"Apply this network change to my alarm",wifi_save:"Save Wi-Fi network",wifi_close:"Close private Wi-Fi form",wifi_note:"Use a compatible WPA2 network. The alarm may lose connectivity while applying the change. This private form expires after five minutes. Closing it cannot undo a change already submitted.",wifi_read_note:"This private query expires after five minutes. The reported network name does not establish connection quality.",wifi_read_received:"Private Wi-Fi query received",wifi_confirmed:"Verisure confirmed the network with a new read.",wifi_input_invalid:"Check the network name, WPA2 passphrase and explicit confirmation.",wifi_unavailable:"Wi-Fi management is unavailable for this installation.",wifi_unconfirmed:"The Wi-Fi result could not be confirmed. Check the current network before starting again. No automatic retry was made.",wifi_expired:"This private Wi-Fi form is no longer current. Open a new form to review and confirm the change.",wifi_paused:"Verisure paused requests. Wait before checking the network or starting again."},es:{installation:"Instalaci\xF3n",choose:"Elige una instalaci\xF3n",refresh:"Actualizar vista",devices:"Dispositivos",empty:"No hay dispositivos f\xEDsicos disponibles.",alias:"Nombre en Verisure",save:"Guardar nombre",read:"Leer participaci\xF3n",day:"Modo d\xEDa",night:"Modo noche",chime:"Timbre del contacto",on:"Activar",off:"Desactivar",yes:"Activado",no:"Desactivado",unknown:"Sin consultar",pending:"Esperando la confirmaci\xF3n de Verisure",confirmed:"Guardado y verificado",read_confirmed:"Ajustes le\xEDdos y verificados",intervention_required:"Se requiere verificaci\xF3n. Contin\xFAa desde Reconfigurar.",unconfirmed:"No se pudo confirmar el resultado. Consulta el ajuste actual antes de reintentar.",catalog_unavailable:"La vista de la instalaci\xF3n no est\xE1 disponible. Actualiza para reintentar.",control_unavailable:"Este control no est\xE1 disponible.",management_disabled:"Gesti\xF3n de la instalaci\xF3n est\xE1 desactivada. Act\xEDvala en las opciones de la integraci\xF3n.",stale:"La informaci\xF3n de la instalaci\xF3n est\xE1 caducada. Espera la pr\xF3xima actualizaci\xF3n.",capabilities_unavailable:"Los permisos actuales no est\xE1n disponibles.",inventory_unavailable:"No se pudo identificar el inventario de forma segura.",restricted:"Este dispositivo no permite cambios compatibles.",settings:"Integraci\xF3n y ajustes protegidos",note:"El nombre cambia en Verisure. Se conservan los nombres y las \xE1reas locales de Home Assistant.",history:"\xDAltima confirmaci\xF3n",source:"Origen",observed:"Observaci\xF3n",state:"Estado",device_program:"Programa del dispositivo",panel_confirmation:"Confirmaci\xF3n del panel",inventory:"Inventario",unknown_state:"Desconocido",stale_state:"Caducado",unconfirmed_state:"Sin confirmar",pending_state:"Pendiente",confirmed_state:"Confirmado",title:"Gesti\xF3n de la instalaci\xF3n",comfort:"Confort y clima",read_comfort:"Consultar Confort y clima",delays:"Tiempos de entrada y salida",read_delays:"Consultar tiempos del panel",delay_empty:"No hay recursos de tiempos observados. Consulta los tiempos del panel para comprobarlos.",delay_refresh_required:"Consulta los tiempos actuales antes de editar. La observaci\xF3n anterior o las opciones permitidas han cambiado.",delay_save:"Guardar tiempo",delay_note:"Los tiempos est\xE1n en segundos. Cada cambio usa los valores confirmados y una lectura nueva para verificar el resultado.",entry_time_total:"Tiempo de entrada total",exit_time_total:"Tiempo de salida total",entry_time_partial:"Tiempo de entrada parcial",exit_time_partial:"Tiempo de salida parcial",entry_time:"Tiempo de entrada",exit_time:"Tiempo de salida",panel_configuration:"Configuraci\xF3n del panel",alarm_partitions:"Configuraci\xF3n de particiones",comfort_confirmed:"Consulta de Confort recibida",comfort_unavailable:"No se pudo consultar Confort. Reintenta expresamente cuando las peticiones est\xE9n disponibles.",indoor:"Sensores Confort",outdoor:"Clima exterior de Verisure",indoor_empty:"Verisure no ha devuelto sensores Confort en esta consulta.",indoor_unknown:"Verisure no ha informado del inventario de Confort.",weather_unknown:"No se ha recibido una previsi\xF3n exterior.",temperature:"Temperatura",humidity:"Humedad",reading_unknown:"Sin datos",comfort_sensor:"Sensor Confort",query_received:"Consulta recibida",sample_time_unknown:"Hora de medici\xF3n del sensor no informada.",comfort_history:"\xDAltima consulta correcta",forecast_days:"Previsi\xF3n por d\xEDa",forecast_day:"D\xEDa",minimum:"M\xEDnima",maximum:"M\xE1xima",menu:"Abrir barra lateral",error:"Acci\xF3n no disponible",keys:"Renombrar una llave o mando",key:"Llave o mando",key_alias:"Nuevo alias",key_confirm:"Guardar este alias en Verisure",key_continue:"Continuar con este cambio",phone:"Tel\xE9fono de verificaci\xF3n",choose_private:"Elige una opci\xF3n",send_sms:"Enviar SMS",code:"C\xF3digo SMS de seis d\xEDgitos",verify:"Verificar y guardar alias",cancel:"Cerrar formulario privado",protected_note:"Elige la llave y confirma su nuevo alias. Este formulario privado caduca a los cinco minutos. Cerrarlo no deshace un cambio ya enviado.",protected_sms_sent:"Verisure ha confirmado el env\xEDo del SMS. Introduce el c\xF3digo para terminar este cambio de alias.",protected_confirmed:"Verisure ha confirmado el alias con una lectura nueva.",protected_input_invalid:"Revisa la opci\xF3n elegida, la confirmaci\xF3n y el formato de los campos.",protected_unconfirmed:"No se pudo confirmar la operaci\xF3n. Consulta el alias actual antes de empezar otra vez. No se ha reintentado autom\xE1ticamente.",protected_unavailable:"La gesti\xF3n de llaves no est\xE1 disponible en esta instalaci\xF3n.",protected_expired:"Este formulario privado ha caducado. Consulta el alias actual antes de iniciar otro cambio.",protected_paused:"Verisure ha pausado las peticiones. Espera antes de consultar el alias o empezar otra vez.",wifi:"Wi-Fi de la alarma",wifi_read:"Consultar red Wi-Fi",wifi_change:"Cambiar red Wi-Fi",wifi_ssid:"Nombre de red (SSID)",wifi_passphrase:"Contrase\xF1a WPA2",wifi_confirm:"Aplicar este cambio de red a mi alarma",wifi_save:"Guardar red Wi-Fi",wifi_close:"Cerrar formulario privado de Wi-Fi",wifi_note:"Usa una red WPA2 compatible. La alarma puede perder conexi\xF3n mientras aplica el cambio. Este formulario privado caduca a los cinco minutos. Cerrarlo no deshace un cambio ya enviado.",wifi_read_note:"Esta consulta privada caduca a los cinco minutos. El nombre de red informado no acredita la calidad de la conexi\xF3n.",wifi_read_received:"Consulta privada de Wi-Fi recibida",wifi_confirmed:"Verisure ha confirmado la red con una lectura nueva.",wifi_input_invalid:"Revisa el nombre de red, la contrase\xF1a WPA2 y la confirmaci\xF3n expresa.",wifi_unavailable:"La gesti\xF3n de Wi-Fi no est\xE1 disponible en esta instalaci\xF3n.",wifi_unconfirmed:"No se pudo confirmar el resultado de Wi-Fi. Consulta la red actual antes de empezar otra vez. No se ha reintentado autom\xE1ticamente.",wifi_expired:"Este formulario privado de Wi-Fi ya no est\xE1 vigente. Abre otro para revisar y confirmar el cambio.",wifi_paused:"Verisure ha pausado las peticiones. Espera antes de consultar la red o empezar otra vez."}},Le=class extends y{static properties={hass:{attribute:!1},narrow:{type:Boolean},panel:{attribute:!1},route:{attribute:!1},_revision:{state:!0}};static styles=T`
    :host {
      display: block;
      color: var(--primary-text-color, #202124);
      background: var(--primary-background-color, #f5f5f5);
      min-height: 100%;
      font-family: var(
        --paper-font-body1_-_font-family,
        Roboto,
        Arial,
        sans-serif
      );
    }
    * {
      box-sizing: border-box;
    }
    header {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 12px 20px;
      background: var(
        --app-header-background-color,
        var(--primary-color, #03a9f4)
      );
      color: var(--app-header-text-color, #fff);
    }
    h1 {
      font-size: 20px;
      margin: 0;
    }
    header button {
      background: transparent;
      color: inherit;
      border: 0;
      font-size: 24px;
      min-width: 44px;
      min-height: 44px;
    }
    main {
      max-width: 1280px;
      margin: auto;
      padding: 24px;
    }
    h2 {
      font-size: 24px;
    }
    p {
      line-height: 1.55;
    }
    .toolbar {
      display: flex;
      align-items: end;
      gap: 16px;
      flex-wrap: wrap;
      margin-bottom: 24px;
    }
    .toolbar label {
      flex: 1;
      min-width: 180px;
      max-width: 480px;
    }
    label {
      display: block;
      font-weight: 500;
    }
    input,
    select {
      display: block;
      width: 100%;
      min-height: 44px;
      margin-top: 8px;
      padding: 10px;
      border: 1px solid var(--divider-color, #aaa);
      border-radius: 8px;
      background: var(--card-background-color, #fff);
      color: inherit;
      font: inherit;
    }
    input[type="checkbox"] {
      display: inline-block;
      width: 22px;
      min-height: 22px;
      margin: 0 8px 0 0;
      vertical-align: middle;
    }
    .private {
      margin: 24px 0;
    }
    .private label {
      width: 100%;
      max-width: 480px;
    }
    .readings {
      display: flex;
      flex-wrap: wrap;
      gap: 16px 32px;
    }
    dt {
      color: var(--secondary-text-color, #666);
    }
    dd {
      margin: 4px 0 0;
      font-size: 20px;
    }
    table {
      border-collapse: collapse;
      width: 100%;
      margin-top: 20px;
    }
    caption {
      text-align: start;
      font-weight: 500;
      margin-bottom: 8px;
    }
    td, th {
      padding: 8px 4px;
      text-align: start;
      border-bottom: 1px solid var(--divider-color, #ddd);
    }
    input:focus-visible,
    select:focus-visible,
    button:focus-visible,
    a:focus-visible {
      outline: 3px solid var(--primary-color, #03a9f4);
      outline-offset: 3px;
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr));
      gap: 20px;
    }
    my-verisure-card-v1 {
      min-width: 0;
    }
    form {
      display: flex;
      flex-direction: column;
      align-items: start;
      gap: 12px;
      margin-bottom: 16px;
    }
    .setting {
      padding: 16px 0;
      border-top: 1px solid var(--divider-color, #ddd);
    }
    .setting h3 {
      margin: 0 0 8px;
      font-size: 16px;
    }
    .actions {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin-top: 8px;
    }
    .status {
      border-inline-start: 4px solid var(--primary-color, #03a9f4);
      padding: 12px;
      margin: 16px 0;
    }
    .error {
      border-color: var(--error-color, #db4437);
    }
    small {
      display: block;
      line-height: 1.6;
      color: var(--secondary-text-color, #666);
      overflow-wrap: anywhere;
    }
    a {
      color: var(--primary-color, #0288d1);
      line-height: 1.8;
    }
    .meta {
      margin: 0 0 12px;
      color: var(--secondary-text-color, #666);
    }
    @media (max-width: 600px) {
      main {
        padding: 16px;
      }
      .toolbar {
        align-items: stretch;
      }
      .toolbar label {
        max-width: none;
      }
      .toolbar my-verisure-button-v1 {
        align-self: start;
      }
    }
  `;constructor(){super(),this._revision=0,this._controller=null,this._protected=null,this._wifi=null,this._privateOpen=!1,this._expiryTimer=null,this._timer=null,this._visibility=()=>{document.hidden||this._refresh()},this._routeChanged=()=>this._controller?.setRoute(window.location.search,this._privateActive())}connectedCallback(){super.connectedCallback(),document.addEventListener("visibilitychange",this._visibility),window.addEventListener("location-changed",this._routeChanged),window.addEventListener("popstate",this._routeChanged),this._connect()}disconnectedCallback(){super.disconnectedCallback(),this._clearPrivateInputs(),document.removeEventListener("visibilitychange",this._visibility),window.removeEventListener("location-changed",this._routeChanged),window.removeEventListener("popstate",this._routeChanged),clearInterval(this._timer),this._timer=null,clearInterval(this._expiryTimer),this._expiryTimer=null,this._protected?.dispose(),this._wifi?.dispose(),this._protected=null,this._wifi=null,this._privateOpen=!1,this._controller?.dispose(),this._controller=null}updated(e){e.has("hass")&&this._connect(),e.has("route")&&this._routeChanged()}_connect(){if(!this.isConnected||!this.hass||this._controller)return;this._controller=new de(t=>this.hass.callWS(t),()=>{this._revision++,this._controller?.flushRoute(this._privateActive())});let e=()=>{let t=this._privateOpen;this._privateOpen=this._privateActive(),this._revision++,t&&!this._privateOpen&&(this._clearPrivateInputs(),this._controller.flushRoute(),this._refresh())};this._protected=new ue((...t)=>this.hass.callApi(...t),e),this._wifi=new _e((...t)=>this.hass.callApi(...t),e),ce(window.location.search).requested?this._routeChanged():this._controller.refresh(),this._expiryTimer=setInterval(()=>{this._protected.tick(),this._wifi.tick()},1e3),this._timer=setInterval(()=>{document.hidden||this._refresh()},15e3)}_refresh(){this.isConnected&&this._controller&&!this._privateActive()&&!this._controller.state.busy&&!this._controller.state.loading&&this._controller.refresh()}_t(e){return si[this.hass?.language?.startsWith("es")?"es":"en"][e]??e}_privateActive(){return!!this._protected?.state.entryId||!!this._wifi?.state.entryId}_clearPrivateInputs(){this.renderRoot?.querySelectorAll(".private form").forEach(e=>e.reset())}_executeDevice(e,t,i){this._privateActive()||this._controller.execute(e,t,i)}_button(e,t,i=!1){return d`<my-verisure-button-v1
      .disabled=${i}
      .state=${w({label:e,variant:"outlined"})}
      @ha-press-request=${t}
    ></my-verisure-button-v1>`}_observation(e,t){let i=e.settings?.[t],a=i?.value,s=typeof a=="boolean"?this._t(a?"yes":"no"):typeof a=="string"?a:typeof a=="number"?a+" s":this._t("unknown");return d`<span>${s}</span>${i?d`<small
              >${this._t("state")}:
              ${this._t(i.state+"_state")}${i.source?d` · ${this._t("source")}: ${this._t(i.source)}`:""}${this._time(i.observed_at)}</small
            >${i.last_confirmed&&i.state!=="confirmed"?d`<small
                  >${this._t("history")}:
                  ${typeof i.last_confirmed.value=="boolean"?this._t(i.last_confirmed.value?"yes":"no"):i.last_confirmed.value??this._t("unknown")}${this._time(i.last_confirmed.observed_at)}</small
                >`:""}`:""}`}_time(e){return typeof e=="number"?d` · ${new Date(e*1e3).toLocaleString(this.hass?.language)}`:""}_setting(e,t,i,a,s,n){return d`<section class="setting" aria-label=${i}>
      <h3>${i}</h3>
      ${this._observation(e,t)}
      ${e.actions.includes(a)?d`<div class="actions">
            ${[!0,!1].map(l=>this._button(this._t(l?"on":"off")+" \xB7 "+i,()=>this._executeDevice(e.reference,a,{[s]:l}),n))}
          </div>`:""}
    </section>`}_device(e,t){return d`<my-verisure-card-v1
      .state=${C({title:e.alias||e.family,headingLevel:3})}
    >
      <p class="meta">${e.family}</p>
      ${e.actions.includes("rename_device")?d`<form
              @submit=${i=>{i.preventDefault();let a=i.currentTarget.elements.namedItem("alias");this._executeDevice(e.reference,"rename_device",{alias:a.value})}}
            >
              <label
                >${this._t("alias")}<input
                  name="alias"
                  aria-label=${this._t("alias")+" \xB7 "+(e.alias||e.family)}
                  .defaultValue=${e.alias??""}
                  maxlength="11"
                  pattern="[a-zA-Z0-9 ]{1,11}"
                  required
                  ?disabled=${t}
              /></label>
              <my-verisure-button-v1
                type="submit"
                .disabled=${t}
                .state=${w({label:this._t("save"),variant:"primary"})}
              ></my-verisure-button-v1>
            </form>
            ${e.settings?.alias?this._observation(e,"alias"):""}`:""}
      ${e.actions.includes("get_sensor_modes")?d`<div class="actions">
            ${this._button(this._t("read"),()=>this._executeDevice(e.reference,"get_sensor_modes",{}),t)}
          </div>`:""}
      ${e.actions.includes("get_sensor_modes")||e.actions.includes("set_sensor_modes")?d`${this._setting(e,"partial_day",this._t("day"),"set_sensor_modes","partial_day",t)}${this._setting(e,"partial_night",this._t("night"),"set_sensor_modes","partial_night",t)}`:""}
      ${e.actions.includes("set_device_chime")?this._setting(e,"chime",this._t("chime"),"set_device_chime","enabled",t):""}
      ${e.actions.length?"":d`<p>${this._t("restricted")}</p>`}
    </my-verisure-card-v1>`}_startKeyRename(){let e=this._controller.state;!this._privateActive()&&!e.busy&&!e.loading&&!e.selected?.reason&&e.selected?.actions.includes("rename_key")&&this._protected.start(e.selected.entry_id)}_privateSelect(e,t,i,a){return d`<label>${t}<select name=${e} required ?disabled=${a}>
      <option value="">${this._t("choose_private")}</option>
      ${i.map(([s,n])=>d`<option value=${s}>${n}</option>`)}
    </select></label>`}_privateForm(){let e=this._protected?.state;return e?d`
      ${e.error?d`<p class="status error" role="alert">${this._t(e.error)}</p>`:""}
      ${e.notice?d`<p class="status" role="status">${this._t(e.notice)}</p>`:""}
      ${e.entryId?d`<section class="private" aria-label=${this._t("keys")}>
        <h2>${this._t("keys")}</h2><p>${this._t("protected_note")}</p>
        ${e.step?d`<form autocomplete="off" @submit=${t=>{t.preventDefault();let i=t.currentTarget,a=Object.fromEntries(new FormData(i));e.step==="key_rename"&&(a.key_confirm=a.key_confirm==="on"),i.reset(),this._protected.submit(a)}}>
          ${e.step==="key_rename"?d`
            ${this._privateSelect("key_ref",this._t("key"),e.options,e.busy)}
            <label>${this._t("key_alias")}<input name="key_alias" maxlength="25" required ?disabled=${e.busy} /></label>
            <label><input name="key_confirm" type="checkbox" required ?disabled=${e.busy} />${this._t("key_confirm")}</label>
          `:e.step==="key_rename_phone"?this._privateSelect("phone_id",this._t("phone"),e.options,e.busy):d`
            <label>${this._t("code")}<input name="otp_code" type="password" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" minlength="6" maxlength="6" required ?disabled=${e.busy} /></label>
          `}
          <my-verisure-button-v1 type="submit" .disabled=${e.busy} .state=${w({label:this._t(e.step==="key_rename"?"key_continue":e.step==="key_rename_phone"?"send_sms":"verify"),variant:"primary"})}></my-verisure-button-v1>
        </form>`:d`<p role="status">${this._t("pending")}</p>`}
        ${this._button(this._t("cancel"),()=>this._protected.cancel(),e.busy)}
      </section>`:""}
    `:""}_reading(e,t,i){return d`<div><dt>${e}</dt><dd>${typeof t=="number"?t+i:this._t("reading_unknown")}</dd></div>`}_wifiControls(e){let t=this._controller?.state.selected,i=A(t,"get_wifi_configuration"),a=t?.reason===null&&Array.isArray(t.private_actions)&&t.private_actions.includes("set_wifi_configuration");return!i&&!a?"":d`<section aria-label=${this._t("wifi")}><h2>${this._t("wifi")}</h2><div class="actions">
      ${i?this._button(this._t("wifi_read"),()=>this._startWifi("read"),e):""}
      ${a?this._button(this._t("wifi_change"),()=>this._startWifi("change"),e):""}
    </div></section>`}_startWifi(e){let t=this._controller.state,i=t.selected;if(this._privateActive()||t.busy||t.loading||i?.reason!==null||i.entry_id!==this._controller.selection)return;let a=e==="read"?i.actions:i.private_actions;Array.isArray(a)&&a.includes(e==="read"?"get_wifi_configuration":"set_wifi_configuration")&&this._wifi.start(i.entry_id,e)}_wifiForm(){let e=this._wifi?.state;return e?d`${e.error?d`<p class="status error" role="alert">${this._t(e.error)}</p>`:""}
      ${e.notice?d`<p class="status" role="status">${this._t(e.notice)}</p>`:""}
      ${e.entryId?d`<section class="private" aria-label=${this._t("wifi")}>
        <h2>${this._t(e.mode==="read"?"wifi_read":"wifi_change")}</h2>
        <p>${this._t(e.mode==="read"?"wifi_read_note":"wifi_note")}</p>
        ${e.step==="wifi_status"?d`<dl><dt>${this._t("wifi_ssid")}</dt><dd>${e.ssid}</dd></dl>`:e.step?d`<form autocomplete="off" @submit=${t=>{t.preventDefault();let i=t.currentTarget,a=Object.fromEntries(new FormData(i));a.wifi_confirm=a.wifi_confirm==="on",i.reset(),this._wifi.submit(a)}}>
            <label>${this._t("wifi_ssid")}<input name="wifi_ssid" maxlength="32" autocomplete="off" required ?disabled=${e.busy} /></label>
            <label>${this._t("wifi_passphrase")}<input name="wifi_passphrase" type="password" minlength="8" maxlength="64" autocomplete="new-password" required ?disabled=${e.busy} /></label>
            <label><input name="wifi_confirm" type="checkbox" required ?disabled=${e.busy} />${this._t("wifi_confirm")}</label>
            <my-verisure-button-v1 type="submit" .disabled=${e.busy} .state=${w({label:this._t("wifi_save"),variant:"primary"})}></my-verisure-button-v1>
          </form>`:d`<p role="status">${this._t("pending")}</p>`}
        ${this._button(this._t("wifi_close"),()=>this._wifi.cancel())}
      </section>`:""}`:""}_comfortView(e){if(!this._controller?.state.selected?.actions.includes("get_comfort"))return"";let t=this._controller.comfortObservation(),i=t.current??t.last_confirmed,a=i?.data;return d`<section aria-label=${this._t("comfort")}>
      <h2>${this._t("comfort")}</h2>
      ${this._button(this._t("read_comfort"),()=>{this._privateActive()||this._controller.readComfort()},e)}
      ${a?d`<div data-comfort-state=${t.state}>
        ${t.state!=="confirmed"?d`<h3>${this._t("comfort_history")} · ${this._t(t.state+"_state")}</h3>`:""}
        <p><small>${this._t("query_received")}${this._time(i.observed_at)}</small></p>
        <div class="grid">
          <my-verisure-card-v1 .state=${C({title:this._t("indoor"),headingLevel:3})}>
            ${a.devices===null?d`<p>${this._t("indoor_unknown")}</p>`:a.devices.length?d`
              <p><small>${this._t("sample_time_unknown")}</small></p>
              ${a.devices.map((s,n)=>d`<section class="setting" aria-label=${s.alias||this._t("comfort_sensor")+" "+(n+1)}>
                <h4>${s.alias||this._t("comfort_sensor")+" "+(n+1)}</h4>
                <dl class="readings">${this._reading(this._t("temperature"),s.temperature," \xB0C")}${this._reading(this._t("humidity"),s.humidity," %")}</dl>
              </section>`)}
            `:d`<p>${this._t("indoor_empty")}</p>`}
          </my-verisure-card-v1>
          <my-verisure-card-v1 .state=${C({title:this._t("outdoor"),headingLevel:3})}>
            ${a.forecast===null?d`<p>${this._t("weather_unknown")}</p>`:d`
              <dl class="readings">${this._reading(this._t("temperature"),a.forecast.temperature," \xB0C")}${this._reading(this._t("humidity"),a.forecast.humidity," %")}</dl>
              ${a.forecast.days.length?d`<table>
                <caption>${this._t("forecast_days")}</caption>
                <thead><tr><th scope="col">${this._t("forecast_day")}</th><th scope="col">${this._t("minimum")}</th><th scope="col">${this._t("maximum")}</th></tr></thead>
                <tbody>${a.forecast.days.map(s=>d`<tr><th scope="row">${s.date}</th><td>${s.minimum===null?this._t("reading_unknown"):s.minimum+" \xB0C"}</td><td>${s.maximum===null?this._t("reading_unknown"):s.maximum+" \xB0C"}</td></tr>`)}</tbody>
              </table>`:""}
            `}
          </my-verisure-card-v1>
        </div>
      </div>`:""}
    </section>`}_delayView(e){let t=this._controller?.state.selected;if(!A(t,"get_entry_exit_delays"))return"";let i=this._controller.panelDelays();return d`<section aria-label=${this._t("delays")}>
      <h2>${this._t("delays")}</h2><p>${this._t("delay_note")}</p>
      ${this._button(this._t("read_delays"),()=>{this._privateActive()||this._controller.readPanelDelays()},e)}
      <p><small>${this._t("state")}: ${this._t(i.read.state+"_state")}${this._time(i.read.observed_at)}</small></p>
      ${i.resources.length?"":d`<p>${this._t("delay_empty")}</p>`}
      <div class="grid">${Se(i.resources,a=>t.entry_id+a.reference,a=>{let s=je(a,i.choices),n=a.kind==="legacy"?this._t("delays"):a.partition_name+" \xB7 "+a.mode_label,l=A(t,a.kind==="legacy"?"set_entry_exit_delays":"set_partition_delays");return d`<my-verisure-card-v1 .state=${C({title:n,headingLevel:3})}>
          ${Object.keys(a.settings).map(o=>d`<section class="setting" aria-label=${this._t(o)}>
            <h4>${this._t(o)}</h4>${this._observation(a,o)}
            ${l?d`<form @submit=${c=>{c.preventDefault(),this._privateActive()||this._controller.editPanelDelay(a.reference,o,c.currentTarget.elements.namedItem("seconds").value,s)}}>
              <label>${this._t(o)} · s<select name="seconds" aria-label=${n+" \xB7 "+this._t(o)+" \xB7 s"} required ?disabled=${e||s===null}>
                <option value="">${this._t("choose_private")}</option>
                ${i.choices[o.startsWith("entry")?"entry":"exit"].map(c=>d`<option value=${String(c)}>${c} s</option>`)}
              </select></label>
              <my-verisure-button-v1 type="submit" .disabled=${e||s===null} .state=${w({label:this._t("delay_save"),variant:"primary"})}></my-verisure-button-v1>
            </form>`:""}
          </section>`)}
        </my-verisure-card-v1>`})}</div>
    </section>`}render(){let e=this._controller?.state??{entries:[],selected:null,loading:!0,busy:!1,error:"",notice:""},t=this._privateActive(),i=e.busy||e.loading||t;return d`<header>
        ${this.narrow?d`<button
              aria-label=${this._t("menu")}
              @click=${()=>this.dispatchEvent(new CustomEvent("hass-toggle-menu",{bubbles:!0,composed:!0}))}
            >
              ☰
            </button>`:""}
        <h1>My Verisure</h1>
      </header>
      <main>
        <h2>${this._t("title")}</h2>
        <p>${this._t("note")}</p>
        <div class="toolbar">
          <label
            >${this._t("installation")}<select
              aria-label=${this._t("installation")}
              .value=${this._controller?.selection??""}
              ?disabled=${e.busy||t}
              @change=${a=>this._controller.select(a.target.value)}
            >
              <option value="" .selected=${!this._controller?.selection}>${this._t("choose")}</option>
              ${e.entries.map(a=>d`<option
                    value=${a.entry_id}
                    .selected=${this._controller?.selection===a.entry_id}
                    ?disabled=${!a.ready}
                  >
                    ${a.title}
                  </option>`)}
            </select></label
          >${this._button(this._t("refresh"),()=>this._refresh(),i)}
        </div>
        <a href="/config/integrations/integration/my_verisure"
          >${this._t("settings")}</a
        >
        ${e.selected?.actions.includes("rename_key")?d`<div class="actions">
          ${this._button(this._t("keys"),()=>this._startKeyRename(),i)}
        </div>`:""}
        ${this._privateForm()}
        ${this._wifiControls(i)}
        ${this._wifiForm()}
        ${e.error?d`<p class="status error" role="alert">
              ${this._t(e.error)}
            </p>`:""}
        ${e.notice?d`<p class="status" role="status">${this._t(e.notice)}</p>`:""}
        ${e.selected?.reason?d`<p class="status" role="status">
              ${this._t(e.selected.reason)}
            </p>`:""}
        ${this._comfortView(i)}
        ${this._delayView(i)}
        ${e.selected?d`<h2>${this._t("devices")}</h2>
              ${e.selected.devices.length?"":d`<p>${this._t("empty")}</p>`}
              <div class="grid">
                ${Se(e.selected.devices,a=>e.selected.entry_id+a.reference,a=>this._device(a,i))}
              </div>`:""}
      </main>`}};customElements.get("my-verisure-panel")||customElements.define("my-verisure-panel",Le);
