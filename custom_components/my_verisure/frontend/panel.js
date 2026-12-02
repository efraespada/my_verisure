/**
 * @license
 * Copyright 2019 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var I=globalThis,B=I.ShadowRoot&&(I.ShadyCSS===void 0||I.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,at=Symbol(),xt=new WeakMap,N=class{constructor(t,e,i){if(this._$cssResult$=!0,i!==at)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=t,this.t=e}get styleSheet(){let t=this.o,e=this.t;if(B&&t===void 0){let i=e!==void 0&&e.length===1;i&&(t=xt.get(e)),t===void 0&&((this.o=t=new CSSStyleSheet).replaceSync(this.cssText),i&&xt.set(e,t))}return t}toString(){return this.cssText}},At=r=>new N(typeof r=="string"?r:r+"",void 0,at),w=(r,...t)=>{let e=r.length===1?r[0]:t.reduce((i,a,s)=>i+(n=>{if(n._$cssResult$===!0)return n.cssText;if(typeof n=="number")return n;throw Error("Value passed to 'css' function must be a 'css' function result: "+n+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(a)+r[s+1],r[0]);return new N(e,r,at)},wt=(r,t)=>{if(B)r.adoptedStyleSheets=t.map(e=>e instanceof CSSStyleSheet?e:e.styleSheet);else for(let e of t){let i=document.createElement("style"),a=I.litNonce;a!==void 0&&i.setAttribute("nonce",a),i.textContent=e.cssText,r.appendChild(i)}},st=B?r=>r:r=>r instanceof CSSStyleSheet?(t=>{let e="";for(let i of t.cssRules)e+=i.cssText;return At(e)})(r):r;/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var{is:se,defineProperty:ne,getOwnPropertyDescriptor:oe,getOwnPropertyNames:le,getOwnPropertySymbols:ce,getPrototypeOf:de}=Object,W=globalThis,Et=W.trustedTypes,he=Et?Et.emptyScript:"",ue=W.reactiveElementPolyfillSupport,L=(r,t)=>r,nt={toAttribute(r,t){switch(t){case Boolean:r=r?he:null;break;case Object:case Array:r=r==null?r:JSON.stringify(r)}return r},fromAttribute(r,t){let e=r;switch(t){case Boolean:e=r!==null;break;case Number:e=r===null?null:Number(r);break;case Object:case Array:try{e=JSON.parse(r)}catch{e=null}}return e}},Ct=(r,t)=>!se(r,t),St={attribute:!0,type:String,converter:nt,reflect:!1,useDefault:!1,hasChanged:Ct};Symbol.metadata??=Symbol("metadata"),W.litPropertyMetadata??=new WeakMap;var _=class extends HTMLElement{static addInitializer(t){this._$Ei(),(this.l??=[]).push(t)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(t,e=St){if(e.state&&(e.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(t)&&((e=Object.create(e)).wrapped=!0),this.elementProperties.set(t,e),!e.noAccessor){let i=Symbol(),a=this.getPropertyDescriptor(t,i,e);a!==void 0&&ne(this.prototype,t,a)}}static getPropertyDescriptor(t,e,i){let{get:a,set:s}=oe(this.prototype,t)??{get(){return this[e]},set(n){this[e]=n}};return{get:a,set(n){let l=a?.call(this);s?.call(this,n),this.requestUpdate(t,l,i)},configurable:!0,enumerable:!0}}static getPropertyOptions(t){return this.elementProperties.get(t)??St}static _$Ei(){if(this.hasOwnProperty(L("elementProperties")))return;let t=de(this);t.finalize(),t.l!==void 0&&(this.l=[...t.l]),this.elementProperties=new Map(t.elementProperties)}static finalize(){if(this.hasOwnProperty(L("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(L("properties"))){let e=this.properties,i=[...le(e),...ce(e)];for(let a of i)this.createProperty(a,e[a])}let t=this[Symbol.metadata];if(t!==null){let e=litPropertyMetadata.get(t);if(e!==void 0)for(let[i,a]of e)this.elementProperties.set(i,a)}this._$Eh=new Map;for(let[e,i]of this.elementProperties){let a=this._$Eu(e,i);a!==void 0&&this._$Eh.set(a,e)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(t){let e=[];if(Array.isArray(t)){let i=new Set(t.flat(1/0).reverse());for(let a of i)e.unshift(st(a))}else t!==void 0&&e.push(st(t));return e}static _$Eu(t,e){let i=e.attribute;return i===!1?void 0:typeof i=="string"?i:typeof t=="string"?t.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(t=>this.enableUpdating=t),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(t=>t(this))}addController(t){(this._$EO??=new Set).add(t),this.renderRoot!==void 0&&this.isConnected&&t.hostConnected?.()}removeController(t){this._$EO?.delete(t)}_$E_(){let t=new Map,e=this.constructor.elementProperties;for(let i of e.keys())this.hasOwnProperty(i)&&(t.set(i,this[i]),delete this[i]);t.size>0&&(this._$Ep=t)}createRenderRoot(){let t=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return wt(t,this.constructor.elementStyles),t}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(t=>t.hostConnected?.())}enableUpdating(t){}disconnectedCallback(){this._$EO?.forEach(t=>t.hostDisconnected?.())}attributeChangedCallback(t,e,i){this._$AK(t,i)}_$ET(t,e){let i=this.constructor.elementProperties.get(t),a=this.constructor._$Eu(t,i);if(a!==void 0&&i.reflect===!0){let s=(i.converter?.toAttribute!==void 0?i.converter:nt).toAttribute(e,i.type);this._$Em=t,s==null?this.removeAttribute(a):this.setAttribute(a,s),this._$Em=null}}_$AK(t,e){let i=this.constructor,a=i._$Eh.get(t);if(a!==void 0&&this._$Em!==a){let s=i.getPropertyOptions(a),n=typeof s.converter=="function"?{fromAttribute:s.converter}:s.converter?.fromAttribute!==void 0?s.converter:nt;this._$Em=a;let l=n.fromAttribute(e,s.type);this[a]=l??this._$Ej?.get(a)??l,this._$Em=null}}requestUpdate(t,e,i,a=!1,s){if(t!==void 0){let n=this.constructor;if(a===!1&&(s=this[t]),i??=n.getPropertyOptions(t),!((i.hasChanged??Ct)(s,e)||i.useDefault&&i.reflect&&s===this._$Ej?.get(t)&&!this.hasAttribute(n._$Eu(t,i))))return;this.C(t,e,i)}this.isUpdatePending===!1&&(this._$ES=this._$EP())}C(t,e,{useDefault:i,reflect:a,wrapped:s},n){i&&!(this._$Ej??=new Map).has(t)&&(this._$Ej.set(t,n??e??this[t]),s!==!0||n!==void 0)||(this._$AL.has(t)||(this.hasUpdated||i||(e=void 0),this._$AL.set(t,e)),a===!0&&this._$Em!==t&&(this._$Eq??=new Set).add(t))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(e){Promise.reject(e)}let t=this.scheduleUpdate();return t!=null&&await t,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(let[a,s]of this._$Ep)this[a]=s;this._$Ep=void 0}let i=this.constructor.elementProperties;if(i.size>0)for(let[a,s]of i){let{wrapped:n}=s,l=this[a];n!==!0||this._$AL.has(a)||l===void 0||this.C(a,void 0,s,l)}}let t=!1,e=this._$AL;try{t=this.shouldUpdate(e),t?(this.willUpdate(e),this._$EO?.forEach(i=>i.hostUpdate?.()),this.update(e)):this._$EM()}catch(i){throw t=!1,this._$EM(),i}t&&this._$AE(e)}willUpdate(t){}_$AE(t){this._$EO?.forEach(e=>e.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(t)),this.updated(t)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(t){return!0}update(t){this._$Eq&&=this._$Eq.forEach(e=>this._$ET(e,this[e])),this._$EM()}updated(t){}firstUpdated(t){}};_.elementStyles=[],_.shadowRootOptions={mode:"open"},_[L("elementProperties")]=new Map,_[L("finalized")]=new Map,ue?.({ReactiveElement:_}),(W.reactiveElementVersions??=[]).push("2.1.2");/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var lt=globalThis,kt=r=>r,K=lt.trustedTypes,Pt=K?K.createPolicy("lit-html",{createHTML:r=>r}):void 0,ct="$lit$",y=`lit$${Math.random().toFixed(9).slice(2)}$`,dt="?"+y,pe=`<${dt}>`,C=document,z=()=>C.createComment(""),j=r=>r===null||typeof r!="object"&&typeof r!="function",ht=Array.isArray,Lt=r=>ht(r)||typeof r?.[Symbol.iterator]=="function",ot=`[ 	
\f\r]`,M=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,Tt=/-->/g,Ot=/>/g,E=RegExp(`>|${ot}(?:([^\\s"'>=/]+)(${ot}*=${ot}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`,"g"),Rt=/'/g,Ut=/"/g,Mt=/^(?:script|style|textarea|title)$/i,ut=r=>(t,...e)=>({_$litType$:r,strings:t,values:e}),p=ut(1),zt=ut(2),jt=ut(3),$=Symbol.for("lit-noChange"),v=Symbol.for("lit-nothing"),Nt=new WeakMap,S=C.createTreeWalker(C,129);function Dt(r,t){if(!ht(r)||!r.hasOwnProperty("raw"))throw Error("invalid template strings array");return Pt!==void 0?Pt.createHTML(t):t}var Ht=(r,t)=>{let e=r.length-1,i=[],a,s=t===2?"<svg>":t===3?"<math>":"",n=M;for(let l=0;l<e;l++){let o=r[l],d,h,c=-1,f=0;for(;f<o.length&&(n.lastIndex=f,h=n.exec(o),h!==null);)f=n.lastIndex,n===M?h[1]==="!--"?n=Tt:h[1]!==void 0?n=Ot:h[2]!==void 0?(Mt.test(h[2])&&(a=RegExp("</"+h[2],"g")),n=E):h[3]!==void 0&&(n=E):n===E?h[0]===">"?(n=a??M,c=-1):h[1]===void 0?c=-2:(c=n.lastIndex-h[2].length,d=h[1],n=h[3]===void 0?E:h[3]==='"'?Ut:Rt):n===Ut||n===Rt?n=E:n===Tt||n===Ot?n=M:(n=E,a=void 0);let u=n===E&&r[l+1].startsWith("/>")?" ":"";s+=n===M?o+pe:c>=0?(i.push(d),o.slice(0,c)+ct+o.slice(c)+y+u):o+y+(c===-2?l:u)}return[Dt(r,s+(r[e]||"<?>")+(t===2?"</svg>":t===3?"</math>":"")),i]},D=class r{constructor({strings:t,_$litType$:e},i){let a;this.parts=[];let s=0,n=0,l=t.length-1,o=this.parts,[d,h]=Ht(t,e);if(this.el=r.createElement(d,i),S.currentNode=this.el.content,e===2||e===3){let c=this.el.content.firstChild;c.replaceWith(...c.childNodes)}for(;(a=S.nextNode())!==null&&o.length<l;){if(a.nodeType===1){if(a.hasAttributes())for(let c of a.getAttributeNames())if(c.endsWith(ct)){let f=h[n++],u=a.getAttribute(c).split(y),m=/([.?@])?(.*)/.exec(f);o.push({type:1,index:s,name:m[2],strings:u,ctor:m[1]==="."?G:m[1]==="?"?Z:m[1]==="@"?J:P}),a.removeAttribute(c)}else c.startsWith(y)&&(o.push({type:6,index:s}),a.removeAttribute(c));if(Mt.test(a.tagName)){let c=a.textContent.split(y),f=c.length-1;if(f>0){a.textContent=K?K.emptyScript:"";for(let u=0;u<f;u++)a.append(c[u],z()),S.nextNode(),o.push({type:2,index:++s});a.append(c[f],z())}}}else if(a.nodeType===8)if(a.data===dt)o.push({type:2,index:s});else{let c=-1;for(;(c=a.data.indexOf(y,c+1))!==-1;)o.push({type:7,index:s}),c+=y.length-1}s++}}static createElement(t,e){let i=C.createElement("template");return i.innerHTML=t,i}};function k(r,t,e=r,i){if(t===$)return t;let a=i!==void 0?e._$Co?.[i]:e._$Cl,s=j(t)?void 0:t._$litDirective$;return a?.constructor!==s&&(a?._$AO?.(!1),s===void 0?a=void 0:(a=new s(r),a._$AT(r,e,i)),i!==void 0?(e._$Co??=[])[i]=a:e._$Cl=a),a!==void 0&&(t=k(r,a._$AS(r,t.values),a,i)),t}var F=class{constructor(t,e){this._$AV=[],this._$AN=void 0,this._$AD=t,this._$AM=e}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(t){let{el:{content:e},parts:i}=this._$AD,a=(t?.creationScope??C).importNode(e,!0);S.currentNode=a;let s=S.nextNode(),n=0,l=0,o=i[0];for(;o!==void 0;){if(n===o.index){let d;o.type===2?d=new O(s,s.nextSibling,this,t):o.type===1?d=new o.ctor(s,o.name,o.strings,this,t):o.type===6&&(d=new Q(s,this,t)),this._$AV.push(d),o=i[++l]}n!==o?.index&&(s=S.nextNode(),n++)}return S.currentNode=C,a}p(t){let e=0;for(let i of this._$AV)i!==void 0&&(i.strings!==void 0?(i._$AI(t,i,e),e+=i.strings.length-2):i._$AI(t[e])),e++}},O=class r{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(t,e,i,a){this.type=2,this._$AH=v,this._$AN=void 0,this._$AA=t,this._$AB=e,this._$AM=i,this.options=a,this._$Cv=a?.isConnected??!0}get parentNode(){let t=this._$AA.parentNode,e=this._$AM;return e!==void 0&&t?.nodeType===11&&(t=e.parentNode),t}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(t,e=this){t=k(this,t,e),j(t)?t===v||t==null||t===""?(this._$AH!==v&&this._$AR(),this._$AH=v):t!==this._$AH&&t!==$&&this._(t):t._$litType$!==void 0?this.$(t):t.nodeType!==void 0?this.T(t):Lt(t)?this.k(t):this._(t)}O(t){return this._$AA.parentNode.insertBefore(t,this._$AB)}T(t){this._$AH!==t&&(this._$AR(),this._$AH=this.O(t))}_(t){this._$AH!==v&&j(this._$AH)?this._$AA.nextSibling.data=t:this.T(C.createTextNode(t)),this._$AH=t}$(t){let{values:e,_$litType$:i}=t,a=typeof i=="number"?this._$AC(t):(i.el===void 0&&(i.el=D.createElement(Dt(i.h,i.h[0]),this.options)),i);if(this._$AH?._$AD===a)this._$AH.p(e);else{let s=new F(a,this),n=s.u(this.options);s.p(e),this.T(n),this._$AH=s}}_$AC(t){let e=Nt.get(t.strings);return e===void 0&&Nt.set(t.strings,e=new D(t)),e}k(t){ht(this._$AH)||(this._$AH=[],this._$AR());let e=this._$AH,i,a=0;for(let s of t)a===e.length?e.push(i=new r(this.O(z()),this.O(z()),this,this.options)):i=e[a],i._$AI(s),a++;a<e.length&&(this._$AR(i&&i._$AB.nextSibling,a),e.length=a)}_$AR(t=this._$AA.nextSibling,e){for(this._$AP?.(!1,!0,e);t!==this._$AB;){let i=kt(t).nextSibling;kt(t).remove(),t=i}}setConnected(t){this._$AM===void 0&&(this._$Cv=t,this._$AP?.(t))}},P=class{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(t,e,i,a,s){this.type=1,this._$AH=v,this._$AN=void 0,this.element=t,this.name=e,this._$AM=a,this.options=s,i.length>2||i[0]!==""||i[1]!==""?(this._$AH=Array(i.length-1).fill(new String),this.strings=i):this._$AH=v}_$AI(t,e=this,i,a){let s=this.strings,n=!1;if(s===void 0)t=k(this,t,e,0),n=!j(t)||t!==this._$AH&&t!==$,n&&(this._$AH=t);else{let l=t,o,d;for(t=s[0],o=0;o<s.length-1;o++)d=k(this,l[i+o],e,o),d===$&&(d=this._$AH[o]),n||=!j(d)||d!==this._$AH[o],d===v?t=v:t!==v&&(t+=(d??"")+s[o+1]),this._$AH[o]=d}n&&!a&&this.j(t)}j(t){t===v?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,t??"")}},G=class extends P{constructor(){super(...arguments),this.type=3}j(t){this.element[this.name]=t===v?void 0:t}},Z=class extends P{constructor(){super(...arguments),this.type=4}j(t){this.element.toggleAttribute(this.name,!!t&&t!==v)}},J=class extends P{constructor(t,e,i,a,s){super(t,e,i,a,s),this.type=5}_$AI(t,e=this){if((t=k(this,t,e,0)??v)===$)return;let i=this._$AH,a=t===v&&i!==v||t.capture!==i.capture||t.once!==i.once||t.passive!==i.passive,s=t!==v&&(i===v||a);a&&this.element.removeEventListener(this.name,this,i),s&&this.element.addEventListener(this.name,this,t),this._$AH=t}handleEvent(t){typeof this._$AH=="function"?this._$AH.call(this.options?.host??this.element,t):this._$AH.handleEvent(t)}},Q=class{constructor(t,e,i){this.element=t,this.type=6,this._$AN=void 0,this._$AM=e,this.options=i}get _$AU(){return this._$AM._$AU}_$AI(t){k(this,t)}},qt={M:ct,P:y,A:dt,C:1,L:Ht,R:F,D:Lt,V:k,I:O,H:P,N:Z,U:J,B:G,F:Q},fe=lt.litHtmlPolyfillSupport;fe?.(D,O),(lt.litHtmlVersions??=[]).push("3.3.3");var Vt=(r,t,e)=>{let i=e?.renderBefore??t,a=i._$litPart$;if(a===void 0){let s=e?.renderBefore??null;i._$litPart$=a=new O(t.insertBefore(z(),s),s,void 0,e??{})}return a._$AI(r),a};/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var pt=globalThis,b=class extends _{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){let t=super.createRenderRoot();return this.renderOptions.renderBefore??=t.firstChild,t}update(t){let e=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(t),this._$Do=Vt(e,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return $}};b._$litElement$=!0,b.finalized=!0,pt.litElementHydrateSupport?.({LitElement:b});var ve=pt.litElementPolyfillSupport;ve?.({LitElement:b});(pt.litElementVersions??=[]).push("4.2.2");/**
 * @license
 * Copyright 2022 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 *//**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var It={ATTRIBUTE:1,CHILD:2,PROPERTY:3,BOOLEAN_ATTRIBUTE:4,EVENT:5,ELEMENT:6},Bt=r=>(...t)=>({_$litDirective$:r,values:t}),Y=class{constructor(t){}get _$AU(){return this._$AM._$AU}_$AT(t,e,i){this._$Ct=t,this._$AM=e,this._$Ci=i}_$AS(t,e){return this.update(t,e)}update(t,e){return this.render(...e)}};/**
 * @license
 * Copyright 2020 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var{I:me}=qt,Wt=r=>r;var Kt=()=>document.createComment(""),R=(r,t,e)=>{let i=r._$AA.parentNode,a=t===void 0?r._$AB:t._$AA;if(e===void 0){let s=i.insertBefore(Kt(),a),n=i.insertBefore(Kt(),a);e=new me(s,n,r,r.options)}else{let s=e._$AB.nextSibling,n=e._$AM,l=n!==r;if(l){let o;e._$AQ?.(r),e._$AM=r,e._$AP!==void 0&&(o=r._$AU)!==n._$AU&&e._$AP(o)}if(s!==a||l){let o=e._$AA;for(;o!==s;){let d=Wt(o).nextSibling;Wt(i).insertBefore(o,a),o=d}}}return e},x=(r,t,e=r)=>(r._$AI(t,e),r),be={},Ft=(r,t=be)=>r._$AH=t,Gt=r=>r._$AH,X=r=>{r._$AR(),r._$AA.remove()};/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var Zt=(r,t,e)=>{let i=new Map;for(let a=t;a<=e;a++)i.set(r[a],a);return i},Jt=Bt(class extends Y{constructor(r){if(super(r),r.type!==It.CHILD)throw Error("repeat() can only be used in text expressions")}dt(r,t,e){let i;e===void 0?e=t:t!==void 0&&(i=t);let a=[],s=[],n=0;for(let l of r)a[n]=i?i(l,n):n,s[n]=e(l,n),n++;return{values:s,keys:a}}render(r,t,e){return this.dt(r,t,e).values}update(r,[t,e,i]){let a=Gt(r),{values:s,keys:n}=this.dt(t,e,i);if(!Array.isArray(a))return this.ut=n,s;let l=this.ut??=[],o=[],d,h,c=0,f=a.length-1,u=0,m=s.length-1;for(;c<=f&&u<=m;)if(a[c]===null)c++;else if(a[f]===null)f--;else if(l[c]===n[u])o[u]=x(a[c],s[u]),c++,u++;else if(l[f]===n[m])o[m]=x(a[f],s[m]),f--,m--;else if(l[c]===n[m])o[m]=x(a[c],s[m]),R(r,o[m+1],a[c]),c++,m--;else if(l[f]===n[u])o[u]=x(a[f],s[u]),R(r,a[c],a[f]),f--,u++;else if(d===void 0&&(d=Zt(n,u,m),h=Zt(l,c,f)),d.has(l[c]))if(d.has(l[f])){let g=h.get(n[u]),rt=g!==void 0?a[g]:null;if(rt===null){let $t=R(r,a[c]);x($t,s[u]),o[u]=$t}else o[u]=x(rt,s[u]),R(r,a[c],rt),a[g]=null;u++}else X(a[f]),f--;else X(a[c]),c++;for(;u<=m;){let g=R(r,o[m+1]);x(g,s[u]),o[u++]=g}for(;c<=f;){let g=a[c++];g!==null&&X(g)}return this.ut=n,Ft(r,o),$}});/**
 * @license
 * Copyright 2020 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var Yt=Symbol.for(""),ge=r=>{if(r?.r===Yt)return r?._$litStatic$};var T=(r,...t)=>({_$litStatic$:t.reduce((e,i,a)=>e+(s=>{if(s._$litStatic$!==void 0)return s._$litStatic$;throw Error(`Value passed to 'literal' function must be a 'literal' result: ${s}. Use 'unsafeStatic' to pass non-literal values, but
            take care to ensure page security.`)})(i)+r[a+1],r[0]),r:Yt}),Qt=new Map,ft=r=>(t,...e)=>{let i=e.length,a,s,n=[],l=[],o,d=0,h=!1;for(;d<i;){for(o=t[d];d<i&&(s=e[d],(a=ge(s))!==void 0);)o+=a+t[++d],h=!0;d!==i&&l.push(s),n.push(o),d++}if(d===i&&n.push(t[i]),h){let c=n.join("$$lit$$");(t=Qt.get(c))===void 0&&(n.raw=n,Qt.set(c,t=n)),e=l}return r(t,...e)},vt=ft(p),Xe=ft(zt),ti=ft(jt);function H(r,t,e=!1){return typeof r!="string"||!r.trim()&&!(e&&r==="")||Array.from(r).length>t?!1:!/[\u0000-\u001f\u007f-\u009f\ud800-\udfff]/u.test(r)}var mt=class extends Error{code="invalid_card";constructor(){super("invalid_card"),this.name="CardInputError"}},_e=[1,2,3,4,5,6],ye=["title","headingLevel","raised"];function Xt(){throw new mt}function q(r){(typeof r!="object"||r===null||Array.isArray(r)||Reflect.ownKeys(r).some(s=>typeof s!="string"||!ye.includes(s)))&&Xt();let t=r,e=t.title===void 0?"":t.title,i=t.headingLevel===void 0?2:t.headingLevel,a=t.raised===void 0?!1:t.raised;return(!H(e,256,!0)||typeof i!="number"||!_e.includes(i)||typeof a!="boolean")&&Xt(),Object.freeze({title:e,headingLevel:i,raised:a})}var $e={1:T`h1`,2:T`h2`,3:T`h3`,4:T`h4`,5:T`h5`,6:T`h6`},ee="[data-vyp-ha-card-projection]";function ie(r){return r instanceof Text?r.data.trim()!=="":r instanceof Element&&(!r.matches(ee)||Array.from(r.childNodes).some(ie))}function te(r){return r.assignedNodes({flatten:!0}).some(ie)}var tt=class extends b{static properties={state:{attribute:!1,noAccessor:!0}};static styles=w`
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
 `;#n=q({});#i=!1;#r=!1;#a=new MutationObserver(t=>{let e=this.querySelector(":scope > [slot=actions]"+ee);t.some(({target:i})=>i.parentNode===this||e?.contains(i))&&this.#e()});get state(){return this.#n}set state(t){let e=q(t),i=this.#n;this.#n=e,this.requestUpdate("state",i)}connectedCallback(){super.connectedCallback(),this.hasUpdated&&(this.#s(),this.#e())}disconnectedCallback(){this.#a.disconnect(),super.disconnectedCallback()}firstUpdated(){this.#s()}#s(){this.#a.observe(this,{childList:!0,characterData:!0,subtree:!0})}#e=()=>{let t=this.shadowRoot,e=te(t.querySelector("slot:not([name])")),i=te(t.querySelector("slot[name=actions]"));e===this.#i&&i===this.#r||(this.#i=e,this.#r=i,this.requestUpdate())};render(){let t=this.state,e=$e[t.headingLevel];return vt`<article class="card" part="card" ?data-raised=${t.raised} aria-labelledby=${t.title?"card-title":v}>
   ${t.title?vt`<${e} class="heading" id="card-title" part="heading">${t.title}</${e}>`:v}
   <div class="content" part="body" ?hidden=${!this.#i}><slot @slotchange=${this.#e}></slot></div>
   <div class="actions" part="actions" ?hidden=${!this.#r}><slot name="actions" @slotchange=${this.#e}></slot></div>
  </article>`}};var V=class extends Error{code="invalid_button";constructor(){super("invalid_button"),this.name="ButtonInputError"}};function A(){throw new V}function U(r){let t=["label","variant","size","loading","loadingLabel","iconOnly","pressed"];(typeof r!="object"||r===null||Array.isArray(r)||!Object.hasOwn(r,"label")||Reflect.ownKeys(r).some(l=>typeof l!="string"||!t.includes(l)))&&A();let e=r;function i(l,o,d){let h=e[l]===void 0?d:e[l];return H(h,o,!1)||A(),h}function a(l){let o=e[l]===void 0?!1:e[l];return typeof o!="boolean"&&A(),o}function s(l,o,d){let h=e[l]===void 0?d:e[l];return(typeof h!="string"||!o.includes(h))&&A(),h}let n=e.pressed===void 0?null:e.pressed;return n!==null&&typeof n!="boolean"&&A(),Object.freeze({label:i("label",256,""),variant:s("variant",["primary","neutral","danger","success","warning","plain","outlined","filled"],"neutral"),size:s("size",["small","medium","large","extra-large"],"medium"),loading:a("loading"),loadingLabel:i("loadingLabel",512,"Working\u2026"),iconOnly:a("iconOnly"),pressed:n})}function bt(r){return r!=="button"&&r!=="submit"&&r!=="reset"&&A(),r}function gt(r){return H(r,128,!0)||A(),r}function _t(r){return(typeof r!="string"||r.length>16384||!r.isWellFormed())&&A(),r}var re={fromAttribute:r=>r??""},xe={fromAttribute:r=>r??"button"};function ae(r){if(typeof r!="boolean")throw new V;return r}var et=class extends b{static formAssociated=!0;static shadowRootOptions={...b.shadowRootOptions,delegatesFocus:!0};static properties={state:{attribute:!1,noAccessor:!0},type:{converter:xe,noAccessor:!0},name:{converter:re,noAccessor:!0},value:{converter:re,noAccessor:!0},disabled:{type:Boolean,noAccessor:!0},formNoValidate:{attribute:"formnovalidate",type:Boolean,noAccessor:!0}};static get observedAttributes(){return[...super.observedAttributes,"form"]}static styles=w`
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
 `;#n=this.attachInternals();#i=U({label:"Action"});#r="button";#a="";#s="";#e=!1;#p=!1;#f=!1;#o=null;#l=0;#v=!1;#m=!1;#c=!1;#d=!1;#y=t=>this.#_(t,!0);connectedCallback(){if(super.connectedCallback(),this.#l++,this.#o===null){let t=document.createElement("button");t.hidden=!0,t.tabIndex=-1,t.slot="native-submitter",t.setAttribute("aria-hidden","true"),t.addEventListener("click",this.#y),this.#o=t,this.append(t)}this.#t()}disconnectedCallback(){super.disconnectedCallback(),this.#l++}attributeChangedCallback(t,e,i){if(!this.#m){try{t==="type"?bt(i??"button"):t==="name"?gt(i??""):t==="value"&&_t(i??"")}catch(a){throw this.#m=!0,e===null?this.removeAttribute(t):this.setAttribute(t,e),this.#m=!1,a}this.#v=!0,super.attributeChangedCallback(t,e,i),this.#v=!1,t==="form"&&this.#t()}}get state(){return this.#i}set state(t){let e=U(t),i=this.#i;this.#i=e,this.#t(),this.requestUpdate("state",i)}get type(){return this.#r}set type(t){let e=bt(t);e!==this.#r&&(this.#r=e,this.#b("type",e),this.#t(),this.requestUpdate())}get name(){return this.#a}set name(t){let e=gt(t);e!==this.#a&&(this.#a=e,this.#b("name",e),this.#t())}get value(){return this.#s}set value(t){let e=_t(t);e!==this.#s&&(this.#s=e,this.#b("value",e),this.#t())}get disabled(){return this.#e}set disabled(t){let e=ae(t);e!==this.#e&&(this.#e=e,this.toggleAttribute("disabled",e),this.#t(),this.requestUpdate())}get formNoValidate(){return this.#f}set formNoValidate(t){let e=ae(t);e!==this.#f&&(this.#f=e,this.toggleAttribute("formnovalidate",e),this.#t())}get form(){return this.#n.form}get submitter(){return this.#o}get#h(){return this.shadowRoot?.querySelector("button")??null}get#u(){return this.disabled||this.#p||this.state.loading}click(){this.#h?.click()}focus(t){this.#h?.focus(t)}blur(){this.#h?.blur()}formDisabledCallback(t){this.#p=t,this.#t(),this.requestUpdate()}formAssociatedCallback(){this.#t()}#b(t,e){!this.#v&&this.getAttribute(t)!==e&&this.setAttribute(t,e)}#t(){let t=this.#o;if(t===null)return;t.type=this.type,t.name=this.name,t.value=this.value,t.disabled=this.#u,t.formNoValidate=this.formNoValidate;let e=this.getAttribute("form");e===null?t.removeAttribute("form"):t.setAttribute("form",e);let i=this.#h;i!==null&&(i.disabled=this.disabled||this.#p)}#g=()=>{let t=a=>this.shadowRoot.querySelector("slot[name="+a+"]").assignedElements({flatten:!0}).length>0,e=t("leading"),i=t("trailing");(e!==this.#c||i!==this.#d)&&(this.#c=e,this.#d=i,this.requestUpdate())};updated(){this.#t(),this.#g()}#_(t,e=!1){if(!this.isConnected||this.#u){t.preventDefault(),t.stopImmediatePropagation();return}if(t.defaultPrevented)return;let i=this.type,a=this.form,s=this.#l,n=new CustomEvent("ha-press-request",{detail:Object.freeze({type:i}),bubbles:!0,composed:!0,cancelable:!0});if(!this.dispatchEvent(n)){t.preventDefault();return}if(e||i==="button"||a===null)return;let l=this.#o;setTimeout(()=>{t.defaultPrevented||!this.isConnected||s!==this.#l||this.#u||this.form!==a||this.type!==i||l.parentNode!==this||(i==="submit"?HTMLFormElement.prototype.requestSubmit.call(a,l):HTMLFormElement.prototype.reset.call(a))})}render(){let t=this.state;return p`<button part="button" type="button" data-variant=${t.variant} data-size=${t.size} ?data-icon-only=${t.iconOnly} data-leading=${String(this.#c)} data-trailing=${String(this.#d)}
  aria-label=${t.label} aria-busy=${String(t.loading)} aria-disabled=${String(this.#u)} aria-pressed=${t.pressed===null?v:String(t.pressed)} @click=${this.#_}>
  <span class="surface" part="surface"><span class="icon leading" aria-hidden="true" inert ?hidden=${!this.#c}><slot name="leading" @slotchange=${this.#g}></slot></span>
  <span class=${t.iconOnly?"label sr-only":"label"}>${t.label}</span>
  <span class="icon trailing" aria-hidden="true" inert ?hidden=${!this.#d}><slot name="trailing" @slotchange=${this.#g}></slot></span>
  ${t.loading?p`<span class="spinner" part="spinner" aria-hidden="true"><svg focusable="false" fill="none"><circle class="track"></circle><circle class="indicator"></circle></svg></span>`:v}</span>
 </button>${t.loading?p`<span class="sr-only" role="status">${t.loadingLabel}</span>`:v}`}};var it=class{constructor(t,e){this.send=t,this.changed=e,this.active=!0,this.selection=null,this.generation=0,this.state={entries:[],selected:null,loading:!1,busy:!1,error:"",notice:""}}dispose(){this.active=!1,this.generation++,this.state.selected=null}async select(t){!this.active||this.state.busy||(this.selection=t||null,this.state.selected=null,this.state.error="",this.state.notice="",await this.refresh())}async refresh(){if(!this.active)return;let t=++this.generation,e=this.selection;this.state.loading=!0,this.changed();try{let i=await this.send({type:"my_verisure/management/catalog",...e?{config_entry_id:e}:{}});if(!this.active||t!==this.generation)return;if(!Array.isArray(i.entries)||(e?i.selected?.entry_id!==e:i.selected!==null))throw Error("catalog_scope");this.state.entries=i.entries,this.state.selected=i.selected}catch{this.active&&t===this.generation&&(this.state.selected=null,this.state.error="catalog_unavailable")}finally{this.active&&t===this.generation&&(this.state.loading=!1,this.changed())}}async execute(t,e,i){if(!this.active||this.state.busy||this.state.loading)return;let a=this.state.selected?.devices.find(s=>s.reference===t);if(!a||!a.actions.includes(e)||!we(e,i)){this.state.error="control_unavailable",this.changed();return}this.state.busy=!0,this.state.error="",this.state.notice="pending",this.changed();try{let s=await this.send({type:"call_service",domain:"my_verisure",service:e,service_data:{device_id:a.device_id,...i},return_response:!0});if(s?.response?.outcome!=="intervention_required"&&!Ae(e,i,s?.response))throw Error("unconfirmed_response");this.active&&(this.state.notice=s?.response?.outcome==="intervention_required"?"intervention_required":e==="get_sensor_modes"?"read_confirmed":"confirmed")}catch{this.active&&(this.state.error="unconfirmed",this.state.notice="")}finally{this.active&&(await this.refresh(),this.state.busy=!1,this.changed())}}};function Ae(r,t,e){if(!e||typeof e!="object"||Array.isArray(e))return!1;let i=Object.keys(e);return r==="rename_device"?i.length===1&&e.alias===t.alias:r==="set_device_chime"?i.length===1&&e.enabled===t.enabled:i.length!==3||!["partial_day","partial_night","total"].every(a=>Object.hasOwn(e,a))?!1:r==="get_sensor_modes"?e.total!==!1&&Object.values(e).every(a=>a===null||typeof a=="boolean"):e.total===!0&&Object.values(e).every(a=>typeof a=="boolean")&&Object.entries(t).every(([a,s])=>e[a]===s)}function we(r,t){if(!t||typeof t!="object"||Array.isArray(t))return!1;let e=Object.keys(t);switch(r){case"rename_device":return e.length===1&&e[0]==="alias"&&typeof t.alias=="string"&&/^[a-zA-Z0-9 ]{1,11}$/.test(t.alias)&&!!t.alias.trim();case"get_sensor_modes":return e.length===0;case"set_sensor_modes":return e.length>0&&e.every(i=>["partial_day","partial_night"].includes(i)&&typeof t[i]=="boolean");case"set_device_chime":return e.length===1&&e[0]==="enabled"&&typeof t.enabled=="boolean";default:return!1}}customElements.get("my-verisure-card-v1")||customElements.define("my-verisure-card-v1",class extends tt{});customElements.get("my-verisure-button-v1")||customElements.define("my-verisure-button-v1",class extends et{});var Ee={en:{installation:"Installation",choose:"Choose an installation",refresh:"Refresh view",devices:"Devices",empty:"No physical devices are available.",alias:"Name in Verisure",save:"Save name",read:"Read participation",day:"Day mode",night:"Night mode",chime:"Contact chime",on:"Enable",off:"Disable",yes:"Enabled",no:"Disabled",unknown:"Not observed",pending:"Waiting for Verisure confirmation",confirmed:"Saved and verified",read_confirmed:"Settings read and verified",intervention_required:"Verification required. Continue through Reconfigure.",unconfirmed:"The result could not be confirmed. Check the current setting before retrying.",catalog_unavailable:"The installation view is unavailable. Refresh to try again.",control_unavailable:"This control is unavailable.",management_disabled:"Installation management is disabled. Enable it in the integration options.",stale:"The installation snapshot is stale. Wait for the next update.",capabilities_unavailable:"Current permissions are unavailable.",inventory_unavailable:"The inventory could not be resolved safely.",restricted:"No supported changes are permitted for this device.",settings:"Integration and protected settings",note:"Device names change in Verisure. Local Home Assistant names and areas are preserved.",history:"Last confirmed",source:"Source",observed:"Observed",state:"State",device_program:"Device program",panel_confirmation:"Panel command confirmation",inventory:"Inventory",unknown_state:"Unknown",stale_state:"Expired",unconfirmed_state:"Unconfirmed",pending_state:"Pending",confirmed_state:"Confirmed",title:"Device settings",menu:"Open sidebar",error:"Action unavailable"},es:{installation:"Instalaci\xF3n",choose:"Elige una instalaci\xF3n",refresh:"Actualizar vista",devices:"Dispositivos",empty:"No hay dispositivos f\xEDsicos disponibles.",alias:"Nombre en Verisure",save:"Guardar nombre",read:"Leer participaci\xF3n",day:"Modo d\xEDa",night:"Modo noche",chime:"Timbre del contacto",on:"Activar",off:"Desactivar",yes:"Activado",no:"Desactivado",unknown:"Sin consultar",pending:"Esperando la confirmaci\xF3n de Verisure",confirmed:"Guardado y verificado",read_confirmed:"Ajustes le\xEDdos y verificados",intervention_required:"Se requiere verificaci\xF3n. Contin\xFAa desde Reconfigurar.",unconfirmed:"No se pudo confirmar el resultado. Consulta el ajuste actual antes de reintentar.",catalog_unavailable:"La vista de la instalaci\xF3n no est\xE1 disponible. Actualiza para reintentar.",control_unavailable:"Este control no est\xE1 disponible.",management_disabled:"Gesti\xF3n de la instalaci\xF3n est\xE1 desactivada. Act\xEDvala en las opciones de la integraci\xF3n.",stale:"La informaci\xF3n de la instalaci\xF3n est\xE1 caducada. Espera la pr\xF3xima actualizaci\xF3n.",capabilities_unavailable:"Los permisos actuales no est\xE1n disponibles.",inventory_unavailable:"No se pudo identificar el inventario de forma segura.",restricted:"Este dispositivo no permite cambios compatibles.",settings:"Integraci\xF3n y ajustes protegidos",note:"El nombre cambia en Verisure. Se conservan los nombres y las \xE1reas locales de Home Assistant.",history:"\xDAltima confirmaci\xF3n",source:"Origen",observed:"Observaci\xF3n",state:"Estado",device_program:"Programa del dispositivo",panel_confirmation:"Confirmaci\xF3n del panel",inventory:"Inventario",unknown_state:"Desconocido",stale_state:"Caducado",unconfirmed_state:"Sin confirmar",pending_state:"Pendiente",confirmed_state:"Confirmado",title:"Ajustes de dispositivos",menu:"Abrir barra lateral",error:"Acci\xF3n no disponible"}},yt=class extends b{static properties={hass:{attribute:!1},narrow:{type:Boolean},panel:{attribute:!1},_revision:{state:!0}};static styles=w`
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
  `;constructor(){super(),this._revision=0,this._controller=null,this._timer=null,this._visibility=()=>{document.hidden||this._refresh()}}connectedCallback(){super.connectedCallback(),document.addEventListener("visibilitychange",this._visibility),this._connect()}disconnectedCallback(){super.disconnectedCallback(),document.removeEventListener("visibilitychange",this._visibility),clearInterval(this._timer),this._timer=null,this._controller?.dispose(),this._controller=null}updated(t){t.has("hass")&&this._connect()}_connect(){!this.isConnected||!this.hass||this._controller||(this._controller=new it(t=>this.hass.callWS(t),()=>{this._revision++}),this._controller.refresh(),this._timer=setInterval(()=>{document.hidden||this._refresh()},15e3))}_refresh(){this._controller&&!this._controller.state.busy&&!this._controller.state.loading&&this._controller.refresh()}_t(t){return Ee[this.hass?.language?.startsWith("es")?"es":"en"][t]??t}_button(t,e,i=!1){return p`<my-verisure-button-v1
      .disabled=${i}
      .state=${U({label:t,variant:"outlined"})}
      @ha-press-request=${e}
    ></my-verisure-button-v1>`}_observation(t,e){let i=t.settings?.[e],a=i?.value,s=typeof a=="boolean"?this._t(a?"yes":"no"):typeof a=="string"?a:this._t("unknown");return p`<span>${s}</span>${i?p`<small
              >${this._t("state")}:
              ${this._t(i.state+"_state")}${i.source?p` · ${this._t("source")}: ${this._t(i.source)}`:""}${this._time(i.observed_at)}</small
            >${i.last_confirmed&&i.state!=="confirmed"?p`<small
                  >${this._t("history")}:
                  ${typeof i.last_confirmed.value=="boolean"?this._t(i.last_confirmed.value?"yes":"no"):i.last_confirmed.value??this._t("unknown")}${this._time(i.last_confirmed.observed_at)}</small
                >`:""}`:""}`}_time(t){return typeof t=="number"?p` · ${new Date(t*1e3).toLocaleString(this.hass?.language)}`:""}_setting(t,e,i,a,s,n){return p`<section class="setting" aria-label=${i}>
      <h3>${i}</h3>
      ${this._observation(t,e)}
      ${t.actions.includes(a)?p`<div class="actions">
            ${[!0,!1].map(l=>this._button(this._t(l?"on":"off")+" \xB7 "+i,()=>this._controller.execute(t.reference,a,{[s]:l}),n))}
          </div>`:""}
    </section>`}_device(t,e){return p`<my-verisure-card-v1
      .state=${q({title:t.alias||t.family,headingLevel:3})}
    >
      <p class="meta">${t.family}</p>
      ${t.actions.includes("rename_device")?p`<form
              @submit=${i=>{i.preventDefault();let a=i.currentTarget.elements.namedItem("alias");this._controller.execute(t.reference,"rename_device",{alias:a.value})}}
            >
              <label
                >${this._t("alias")}<input
                  name="alias"
                  aria-label=${this._t("alias")+" \xB7 "+(t.alias||t.family)}
                  .defaultValue=${t.alias??""}
                  maxlength="11"
                  pattern="[a-zA-Z0-9 ]{1,11}"
                  required
                  ?disabled=${e}
              /></label>
              <my-verisure-button-v1
                type="submit"
                .disabled=${e}
                .state=${U({label:this._t("save"),variant:"primary"})}
              ></my-verisure-button-v1>
            </form>
            ${t.settings?.alias?this._observation(t,"alias"):""}`:""}
      ${t.actions.includes("get_sensor_modes")?p`<div class="actions">
            ${this._button(this._t("read"),()=>this._controller.execute(t.reference,"get_sensor_modes",{}),e)}
          </div>`:""}
      ${t.actions.includes("get_sensor_modes")||t.actions.includes("set_sensor_modes")?p`${this._setting(t,"partial_day",this._t("day"),"set_sensor_modes","partial_day",e)}${this._setting(t,"partial_night",this._t("night"),"set_sensor_modes","partial_night",e)}`:""}
      ${t.actions.includes("set_device_chime")?this._setting(t,"chime",this._t("chime"),"set_device_chime","enabled",e):""}
      ${t.actions.length?"":p`<p>${this._t("restricted")}</p>`}
    </my-verisure-card-v1>`}render(){let t=this._controller?.state??{entries:[],selected:null,loading:!0,busy:!1,error:"",notice:""},e=t.busy||t.loading;return p`<header>
        ${this.narrow?p`<button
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
              ?disabled=${t.busy}
              @change=${i=>this._controller.select(i.target.value)}
            >
              <option value="">${this._t("choose")}</option>
              ${t.entries.map(i=>p`<option
                    value=${i.entry_id}
                    ?disabled=${!i.ready}
                  >
                    ${i.title}
                  </option>`)}
            </select></label
          >${this._button(this._t("refresh"),()=>this._refresh(),e)}
        </div>
        <a href="/config/integrations/integration/my_verisure"
          >${this._t("settings")}</a
        >
        ${t.error?p`<p class="status error" role="alert">
              ${this._t(t.error)}
            </p>`:""}
        ${t.notice?p`<p class="status" role="status">${this._t(t.notice)}</p>`:""}
        ${t.selected?.reason?p`<p class="status" role="status">
              ${this._t(t.selected.reason)}
            </p>`:""}
        ${t.selected?p`<h2>${this._t("devices")}</h2>
              ${t.selected.devices.length?"":p`<p>${this._t("empty")}</p>`}
              <div class="grid">
                ${Jt(t.selected.devices,i=>t.selected.entry_id+i.reference,i=>this._device(i,e))}
              </div>`:""}
      </main>`}};customElements.get("my-verisure-panel")||customElements.define("my-verisure-panel",yt);
