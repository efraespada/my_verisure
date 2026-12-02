/**
 * @license
 * Copyright 2019 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var B=globalThis,W=B.ShadowRoot&&(B.ShadyCSS===void 0||B.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,lt=Symbol(),Et=new WeakMap,U=class{constructor(t,e,i){if(this._$cssResult$=!0,i!==lt)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=t,this.t=e}get styleSheet(){let t=this.o,e=this.t;if(W&&t===void 0){let i=e!==void 0&&e.length===1;i&&(t=Et.get(e)),t===void 0&&((this.o=t=new CSSStyleSheet).replaceSync(this.cssText),i&&Et.set(e,t))}return t}toString(){return this.cssText}},St=a=>new U(typeof a=="string"?a:a+"",void 0,lt),A=(a,...t)=>{let e=a.length===1?a[0]:t.reduce((i,r,s)=>i+(n=>{if(n._$cssResult$===!0)return n.cssText;if(typeof n=="number")return n;throw Error("Value passed to 'css' function must be a 'css' function result: "+n+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(r)+a[s+1],a[0]);return new U(e,a,lt)},Tt=(a,t)=>{if(W)a.adoptedStyleSheets=t.map(e=>e instanceof CSSStyleSheet?e:e.styleSheet);else for(let e of t){let i=document.createElement("style"),r=B.litNonce;r!==void 0&&i.setAttribute("nonce",r),i.textContent=e.cssText,a.appendChild(i)}},ct=W?a=>a:a=>a instanceof CSSStyleSheet?(t=>{let e="";for(let i of t.cssRules)e+=i.cssText;return St(e)})(a):a;/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var{is:fe,defineProperty:me,getOwnPropertyDescriptor:_e,getOwnPropertyNames:ve,getOwnPropertySymbols:ye,getPrototypeOf:be}=Object,K=globalThis,Ot=K.trustedTypes,ge=Ot?Ot.emptyScript:"",$e=K.reactiveElementPolyfillSupport,L=(a,t)=>a,dt={toAttribute(a,t){switch(t){case Boolean:a=a?ge:null;break;case Object:case Array:a=a==null?a:JSON.stringify(a)}return a},fromAttribute(a,t){let e=a;switch(t){case Boolean:e=a!==null;break;case Number:e=a===null?null:Number(a);break;case Object:case Array:try{e=JSON.parse(a)}catch{e=null}}return e}},Nt=(a,t)=>!fe(a,t),Pt={attribute:!0,type:String,converter:dt,reflect:!1,useDefault:!1,hasChanged:Nt};Symbol.metadata??=Symbol("metadata"),K.litPropertyMetadata??=new WeakMap;var b=class extends HTMLElement{static addInitializer(t){this._$Ei(),(this.l??=[]).push(t)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(t,e=Pt){if(e.state&&(e.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(t)&&((e=Object.create(e)).wrapped=!0),this.elementProperties.set(t,e),!e.noAccessor){let i=Symbol(),r=this.getPropertyDescriptor(t,i,e);r!==void 0&&me(this.prototype,t,r)}}static getPropertyDescriptor(t,e,i){let{get:r,set:s}=_e(this.prototype,t)??{get(){return this[e]},set(n){this[e]=n}};return{get:r,set(n){let l=r?.call(this);s?.call(this,n),this.requestUpdate(t,l,i)},configurable:!0,enumerable:!0}}static getPropertyOptions(t){return this.elementProperties.get(t)??Pt}static _$Ei(){if(this.hasOwnProperty(L("elementProperties")))return;let t=be(this);t.finalize(),t.l!==void 0&&(this.l=[...t.l]),this.elementProperties=new Map(t.elementProperties)}static finalize(){if(this.hasOwnProperty(L("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(L("properties"))){let e=this.properties,i=[...ve(e),...ye(e)];for(let r of i)this.createProperty(r,e[r])}let t=this[Symbol.metadata];if(t!==null){let e=litPropertyMetadata.get(t);if(e!==void 0)for(let[i,r]of e)this.elementProperties.set(i,r)}this._$Eh=new Map;for(let[e,i]of this.elementProperties){let r=this._$Eu(e,i);r!==void 0&&this._$Eh.set(r,e)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(t){let e=[];if(Array.isArray(t)){let i=new Set(t.flat(1/0).reverse());for(let r of i)e.unshift(ct(r))}else t!==void 0&&e.push(ct(t));return e}static _$Eu(t,e){let i=e.attribute;return i===!1?void 0:typeof i=="string"?i:typeof t=="string"?t.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(t=>this.enableUpdating=t),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(t=>t(this))}addController(t){(this._$EO??=new Set).add(t),this.renderRoot!==void 0&&this.isConnected&&t.hostConnected?.()}removeController(t){this._$EO?.delete(t)}_$E_(){let t=new Map,e=this.constructor.elementProperties;for(let i of e.keys())this.hasOwnProperty(i)&&(t.set(i,this[i]),delete this[i]);t.size>0&&(this._$Ep=t)}createRenderRoot(){let t=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return Tt(t,this.constructor.elementStyles),t}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(t=>t.hostConnected?.())}enableUpdating(t){}disconnectedCallback(){this._$EO?.forEach(t=>t.hostDisconnected?.())}attributeChangedCallback(t,e,i){this._$AK(t,i)}_$ET(t,e){let i=this.constructor.elementProperties.get(t),r=this.constructor._$Eu(t,i);if(r!==void 0&&i.reflect===!0){let s=(i.converter?.toAttribute!==void 0?i.converter:dt).toAttribute(e,i.type);this._$Em=t,s==null?this.removeAttribute(r):this.setAttribute(r,s),this._$Em=null}}_$AK(t,e){let i=this.constructor,r=i._$Eh.get(t);if(r!==void 0&&this._$Em!==r){let s=i.getPropertyOptions(r),n=typeof s.converter=="function"?{fromAttribute:s.converter}:s.converter?.fromAttribute!==void 0?s.converter:dt;this._$Em=r;let l=n.fromAttribute(e,s.type);this[r]=l??this._$Ej?.get(r)??l,this._$Em=null}}requestUpdate(t,e,i,r=!1,s){if(t!==void 0){let n=this.constructor;if(r===!1&&(s=this[t]),i??=n.getPropertyOptions(t),!((i.hasChanged??Nt)(s,e)||i.useDefault&&i.reflect&&s===this._$Ej?.get(t)&&!this.hasAttribute(n._$Eu(t,i))))return;this.C(t,e,i)}this.isUpdatePending===!1&&(this._$ES=this._$EP())}C(t,e,{useDefault:i,reflect:r,wrapped:s},n){i&&!(this._$Ej??=new Map).has(t)&&(this._$Ej.set(t,n??e??this[t]),s!==!0||n!==void 0)||(this._$AL.has(t)||(this.hasUpdated||i||(e=void 0),this._$AL.set(t,e)),r===!0&&this._$Em!==t&&(this._$Eq??=new Set).add(t))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(e){Promise.reject(e)}let t=this.scheduleUpdate();return t!=null&&await t,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(let[r,s]of this._$Ep)this[r]=s;this._$Ep=void 0}let i=this.constructor.elementProperties;if(i.size>0)for(let[r,s]of i){let{wrapped:n}=s,l=this[r];n!==!0||this._$AL.has(r)||l===void 0||this.C(r,void 0,s,l)}}let t=!1,e=this._$AL;try{t=this.shouldUpdate(e),t?(this.willUpdate(e),this._$EO?.forEach(i=>i.hostUpdate?.()),this.update(e)):this._$EM()}catch(i){throw t=!1,this._$EM(),i}t&&this._$AE(e)}willUpdate(t){}_$AE(t){this._$EO?.forEach(e=>e.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(t)),this.updated(t)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(t){return!0}update(t){this._$Eq&&=this._$Eq.forEach(e=>this._$ET(e,this[e])),this._$EM()}updated(t){}firstUpdated(t){}};b.elementStyles=[],b.shadowRootOptions={mode:"open"},b[L("elementProperties")]=new Map,b[L("finalized")]=new Map,$e?.({ReactiveElement:b}),(K.reactiveElementVersions??=[]).push("2.1.2");/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var ut=globalThis,Rt=a=>a,F=ut.trustedTypes,Mt=F?F.createPolicy("lit-html",{createHTML:a=>a}):void 0,pt="$lit$",g=`lit$${Math.random().toFixed(9).slice(2)}$`,ft="?"+g,xe=`<${ft}>`,E=document,q=()=>E.createComment(""),z=a=>a===null||typeof a!="object"&&typeof a!="function",mt=Array.isArray,Vt=a=>mt(a)||typeof a?.[Symbol.iterator]=="function",ht=`[ 	
\f\r]`,j=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,Ut=/-->/g,Lt=/>/g,k=RegExp(`>|${ht}(?:([^\\s"'>=/]+)(${ht}*=${ht}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`,"g"),jt=/'/g,qt=/"/g,Ht=/^(?:script|style|textarea|title)$/i,_t=a=>(t,...e)=>({_$litType$:a,strings:t,values:e}),d=_t(1),Dt=_t(2),It=_t(3),$=Symbol.for("lit-noChange"),m=Symbol.for("lit-nothing"),zt=new WeakMap,C=E.createTreeWalker(E,129);function Bt(a,t){if(!mt(a)||!a.hasOwnProperty("raw"))throw Error("invalid template strings array");return Mt!==void 0?Mt.createHTML(t):t}var Wt=(a,t)=>{let e=a.length-1,i=[],r,s=t===2?"<svg>":t===3?"<math>":"",n=j;for(let l=0;l<e;l++){let o=a[l],c,u,h=-1,f=0;for(;f<o.length&&(n.lastIndex=f,u=n.exec(o),u!==null);)f=n.lastIndex,n===j?u[1]==="!--"?n=Ut:u[1]!==void 0?n=Lt:u[2]!==void 0?(Ht.test(u[2])&&(r=RegExp("</"+u[2],"g")),n=k):u[3]!==void 0&&(n=k):n===k?u[0]===">"?(n=r??j,h=-1):u[1]===void 0?h=-2:(h=n.lastIndex-u[2].length,c=u[1],n=u[3]===void 0?k:u[3]==='"'?qt:jt):n===qt||n===jt?n=k:n===Ut||n===Lt?n=j:(n=k,r=void 0);let p=n===k&&a[l+1].startsWith("/>")?" ":"";s+=n===j?o+xe:h>=0?(i.push(c),o.slice(0,h)+pt+o.slice(h)+g+p):o+g+(h===-2?l:p)}return[Bt(a,s+(a[e]||"<?>")+(t===2?"</svg>":t===3?"</math>":"")),i]},V=class a{constructor({strings:t,_$litType$:e},i){let r;this.parts=[];let s=0,n=0,l=t.length-1,o=this.parts,[c,u]=Wt(t,e);if(this.el=a.createElement(c,i),C.currentNode=this.el.content,e===2||e===3){let h=this.el.content.firstChild;h.replaceWith(...h.childNodes)}for(;(r=C.nextNode())!==null&&o.length<l;){if(r.nodeType===1){if(r.hasAttributes())for(let h of r.getAttributeNames())if(h.endsWith(pt)){let f=u[n++],p=r.getAttribute(h).split(g),_=/([.?@])?(.*)/.exec(f);o.push({type:1,index:s,name:_[2],strings:p,ctor:_[1]==="."?Z:_[1]==="?"?J:_[1]==="@"?Q:T}),r.removeAttribute(h)}else h.startsWith(g)&&(o.push({type:6,index:s}),r.removeAttribute(h));if(Ht.test(r.tagName)){let h=r.textContent.split(g),f=h.length-1;if(f>0){r.textContent=F?F.emptyScript:"";for(let p=0;p<f;p++)r.append(h[p],q()),C.nextNode(),o.push({type:2,index:++s});r.append(h[f],q())}}}else if(r.nodeType===8)if(r.data===ft)o.push({type:2,index:s});else{let h=-1;for(;(h=r.data.indexOf(g,h+1))!==-1;)o.push({type:7,index:s}),h+=g.length-1}s++}}static createElement(t,e){let i=E.createElement("template");return i.innerHTML=t,i}};function S(a,t,e=a,i){if(t===$)return t;let r=i!==void 0?e._$Co?.[i]:e._$Cl,s=z(t)?void 0:t._$litDirective$;return r?.constructor!==s&&(r?._$AO?.(!1),s===void 0?r=void 0:(r=new s(a),r._$AT(a,e,i)),i!==void 0?(e._$Co??=[])[i]=r:e._$Cl=r),r!==void 0&&(t=S(a,r._$AS(a,t.values),r,i)),t}var G=class{constructor(t,e){this._$AV=[],this._$AN=void 0,this._$AD=t,this._$AM=e}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(t){let{el:{content:e},parts:i}=this._$AD,r=(t?.creationScope??E).importNode(e,!0);C.currentNode=r;let s=C.nextNode(),n=0,l=0,o=i[0];for(;o!==void 0;){if(n===o.index){let c;o.type===2?c=new R(s,s.nextSibling,this,t):o.type===1?c=new o.ctor(s,o.name,o.strings,this,t):o.type===6&&(c=new X(s,this,t)),this._$AV.push(c),o=i[++l]}n!==o?.index&&(s=C.nextNode(),n++)}return C.currentNode=E,r}p(t){let e=0;for(let i of this._$AV)i!==void 0&&(i.strings!==void 0?(i._$AI(t,i,e),e+=i.strings.length-2):i._$AI(t[e])),e++}},R=class a{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(t,e,i,r){this.type=2,this._$AH=m,this._$AN=void 0,this._$AA=t,this._$AB=e,this._$AM=i,this.options=r,this._$Cv=r?.isConnected??!0}get parentNode(){let t=this._$AA.parentNode,e=this._$AM;return e!==void 0&&t?.nodeType===11&&(t=e.parentNode),t}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(t,e=this){t=S(this,t,e),z(t)?t===m||t==null||t===""?(this._$AH!==m&&this._$AR(),this._$AH=m):t!==this._$AH&&t!==$&&this._(t):t._$litType$!==void 0?this.$(t):t.nodeType!==void 0?this.T(t):Vt(t)?this.k(t):this._(t)}O(t){return this._$AA.parentNode.insertBefore(t,this._$AB)}T(t){this._$AH!==t&&(this._$AR(),this._$AH=this.O(t))}_(t){this._$AH!==m&&z(this._$AH)?this._$AA.nextSibling.data=t:this.T(E.createTextNode(t)),this._$AH=t}$(t){let{values:e,_$litType$:i}=t,r=typeof i=="number"?this._$AC(t):(i.el===void 0&&(i.el=V.createElement(Bt(i.h,i.h[0]),this.options)),i);if(this._$AH?._$AD===r)this._$AH.p(e);else{let s=new G(r,this),n=s.u(this.options);s.p(e),this.T(n),this._$AH=s}}_$AC(t){let e=zt.get(t.strings);return e===void 0&&zt.set(t.strings,e=new V(t)),e}k(t){mt(this._$AH)||(this._$AH=[],this._$AR());let e=this._$AH,i,r=0;for(let s of t)r===e.length?e.push(i=new a(this.O(q()),this.O(q()),this,this.options)):i=e[r],i._$AI(s),r++;r<e.length&&(this._$AR(i&&i._$AB.nextSibling,r),e.length=r)}_$AR(t=this._$AA.nextSibling,e){for(this._$AP?.(!1,!0,e);t!==this._$AB;){let i=Rt(t).nextSibling;Rt(t).remove(),t=i}}setConnected(t){this._$AM===void 0&&(this._$Cv=t,this._$AP?.(t))}},T=class{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(t,e,i,r,s){this.type=1,this._$AH=m,this._$AN=void 0,this.element=t,this.name=e,this._$AM=r,this.options=s,i.length>2||i[0]!==""||i[1]!==""?(this._$AH=Array(i.length-1).fill(new String),this.strings=i):this._$AH=m}_$AI(t,e=this,i,r){let s=this.strings,n=!1;if(s===void 0)t=S(this,t,e,0),n=!z(t)||t!==this._$AH&&t!==$,n&&(this._$AH=t);else{let l=t,o,c;for(t=s[0],o=0;o<s.length-1;o++)c=S(this,l[i+o],e,o),c===$&&(c=this._$AH[o]),n||=!z(c)||c!==this._$AH[o],c===m?t=m:t!==m&&(t+=(c??"")+s[o+1]),this._$AH[o]=c}n&&!r&&this.j(t)}j(t){t===m?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,t??"")}},Z=class extends T{constructor(){super(...arguments),this.type=3}j(t){this.element[this.name]=t===m?void 0:t}},J=class extends T{constructor(){super(...arguments),this.type=4}j(t){this.element.toggleAttribute(this.name,!!t&&t!==m)}},Q=class extends T{constructor(t,e,i,r,s){super(t,e,i,r,s),this.type=5}_$AI(t,e=this){if((t=S(this,t,e,0)??m)===$)return;let i=this._$AH,r=t===m&&i!==m||t.capture!==i.capture||t.once!==i.once||t.passive!==i.passive,s=t!==m&&(i===m||r);r&&this.element.removeEventListener(this.name,this,i),s&&this.element.addEventListener(this.name,this,t),this._$AH=t}handleEvent(t){typeof this._$AH=="function"?this._$AH.call(this.options?.host??this.element,t):this._$AH.handleEvent(t)}},X=class{constructor(t,e,i){this.element=t,this.type=6,this._$AN=void 0,this._$AM=e,this.options=i}get _$AU(){return this._$AM._$AU}_$AI(t){S(this,t)}},Kt={M:pt,P:g,A:ft,C:1,L:Wt,R:G,D:Vt,V:S,I:R,H:T,N:J,U:Q,B:Z,F:X},we=ut.litHtmlPolyfillSupport;we?.(V,R),(ut.litHtmlVersions??=[]).push("3.3.3");var Ft=(a,t,e)=>{let i=e?.renderBefore??t,r=i._$litPart$;if(r===void 0){let s=e?.renderBefore??null;i._$litPart$=r=new R(t.insertBefore(q(),s),s,void 0,e??{})}return r._$AI(a),r};/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var vt=globalThis,v=class extends b{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){let t=super.createRenderRoot();return this.renderOptions.renderBefore??=t.firstChild,t}update(t){let e=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(t),this._$Do=Ft(e,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return $}};v._$litElement$=!0,v.finalized=!0,vt.litElementHydrateSupport?.({LitElement:v});var Ae=vt.litElementPolyfillSupport;Ae?.({LitElement:v});(vt.litElementVersions??=[]).push("4.2.2");/**
 * @license
 * Copyright 2022 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 *//**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var Gt={ATTRIBUTE:1,CHILD:2,PROPERTY:3,BOOLEAN_ATTRIBUTE:4,EVENT:5,ELEMENT:6},Zt=a=>(...t)=>({_$litDirective$:a,values:t}),Y=class{constructor(t){}get _$AU(){return this._$AM._$AU}_$AT(t,e,i){this._$Ct=t,this._$AM=e,this._$Ci=i}_$AS(t,e){return this.update(t,e)}update(t,e){return this.render(...e)}};/**
 * @license
 * Copyright 2020 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var{I:ke}=Kt,Jt=a=>a;var Qt=()=>document.createComment(""),M=(a,t,e)=>{let i=a._$AA.parentNode,r=t===void 0?a._$AB:t._$AA;if(e===void 0){let s=i.insertBefore(Qt(),r),n=i.insertBefore(Qt(),r);e=new ke(s,n,a,a.options)}else{let s=e._$AB.nextSibling,n=e._$AM,l=n!==a;if(l){let o;e._$AQ?.(a),e._$AM=a,e._$AP!==void 0&&(o=a._$AU)!==n._$AU&&e._$AP(o)}if(s!==r||l){let o=e._$AA;for(;o!==s;){let c=Jt(o).nextSibling;Jt(i).insertBefore(o,r),o=c}}}return e},x=(a,t,e=a)=>(a._$AI(t,e),a),Ce={},Xt=(a,t=Ce)=>a._$AH=t,Yt=a=>a._$AH,tt=a=>{a._$AR(),a._$AA.remove()};/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var te=(a,t,e)=>{let i=new Map;for(let r=t;r<=e;r++)i.set(a[r],r);return i},ee=Zt(class extends Y{constructor(a){if(super(a),a.type!==Gt.CHILD)throw Error("repeat() can only be used in text expressions")}dt(a,t,e){let i;e===void 0?e=t:t!==void 0&&(i=t);let r=[],s=[],n=0;for(let l of a)r[n]=i?i(l,n):n,s[n]=e(l,n),n++;return{values:s,keys:r}}render(a,t,e){return this.dt(a,t,e).values}update(a,[t,e,i]){let r=Yt(a),{values:s,keys:n}=this.dt(t,e,i);if(!Array.isArray(r))return this.ut=n,s;let l=this.ut??=[],o=[],c,u,h=0,f=r.length-1,p=0,_=s.length-1;for(;h<=f&&p<=_;)if(r[h]===null)h++;else if(r[f]===null)f--;else if(l[h]===n[p])o[p]=x(r[h],s[p]),h++,p++;else if(l[f]===n[_])o[_]=x(r[f],s[_]),f--,_--;else if(l[h]===n[_])o[_]=x(r[h],s[_]),M(a,o[_+1],r[h]),h++,_--;else if(l[f]===n[p])o[p]=x(r[f],s[p]),M(a,r[h],r[f]),f--,p++;else if(c===void 0&&(c=te(n,p,_),u=te(l,h,f)),c.has(l[h]))if(c.has(l[f])){let y=u.get(n[p]),ot=y!==void 0?r[y]:null;if(ot===null){let Ct=M(a,r[h]);x(Ct,s[p]),o[p]=Ct}else o[p]=x(ot,s[p]),M(a,r[h],ot),r[y]=null;p++}else tt(r[f]),f--;else tt(r[h]),h++;for(;p<=_;){let y=M(a,o[_+1]);x(y,s[p]),o[p++]=y}for(;h<=f;){let y=r[h++];y!==null&&tt(y)}return this.ut=n,Xt(a,o),$}});/**
 * @license
 * Copyright 2020 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var re=Symbol.for(""),Ee=a=>{if(a?.r===re)return a?._$litStatic$};var O=(a,...t)=>({_$litStatic$:t.reduce((e,i,r)=>e+(s=>{if(s._$litStatic$!==void 0)return s._$litStatic$;throw Error(`Value passed to 'literal' function must be a 'literal' result: ${s}. Use 'unsafeStatic' to pass non-literal values, but
            take care to ensure page security.`)})(i)+a[r+1],a[0]),r:re}),ie=new Map,yt=a=>(t,...e)=>{let i=e.length,r,s,n=[],l=[],o,c=0,u=!1;for(;c<i;){for(o=t[c];c<i&&(s=e[c],(r=Ee(s))!==void 0);)o+=r+t[++c],u=!0;c!==i&&l.push(s),n.push(o),c++}if(c===i&&n.push(t[i]),u){let h=n.join("$$lit$$");(t=ie.get(h))===void 0&&(n.raw=n,ie.set(h,t=n)),e=l}return a(t,...e)},bt=yt(d),li=yt(Dt),ci=yt(It);function H(a,t,e=!1){return typeof a!="string"||!a.trim()&&!(e&&a==="")||Array.from(a).length>t?!1:!/[\u0000-\u001f\u007f-\u009f\ud800-\udfff]/u.test(a)}var gt=class extends Error{code="invalid_card";constructor(){super("invalid_card"),this.name="CardInputError"}},Se=[1,2,3,4,5,6],Te=["title","headingLevel","raised"];function ae(){throw new gt}function P(a){(typeof a!="object"||a===null||Array.isArray(a)||Reflect.ownKeys(a).some(s=>typeof s!="string"||!Te.includes(s)))&&ae();let t=a,e=t.title===void 0?"":t.title,i=t.headingLevel===void 0?2:t.headingLevel,r=t.raised===void 0?!1:t.raised;return(!H(e,256,!0)||typeof i!="number"||!Se.includes(i)||typeof r!="boolean")&&ae(),Object.freeze({title:e,headingLevel:i,raised:r})}var Oe={1:O`h1`,2:O`h2`,3:O`h3`,4:O`h4`,5:O`h5`,6:O`h6`},ne="[data-vyp-ha-card-projection]";function oe(a){return a instanceof Text?a.data.trim()!=="":a instanceof Element&&(!a.matches(ne)||Array.from(a.childNodes).some(oe))}function se(a){return a.assignedNodes({flatten:!0}).some(oe)}var et=class extends v{static properties={state:{attribute:!1,noAccessor:!0}};static styles=A`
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
 `;#n=P({});#i=!1;#r=!1;#a=new MutationObserver(t=>{let e=this.querySelector(":scope > [slot=actions]"+ne);t.some(({target:i})=>i.parentNode===this||e?.contains(i))&&this.#e()});get state(){return this.#n}set state(t){let e=P(t),i=this.#n;this.#n=e,this.requestUpdate("state",i)}connectedCallback(){super.connectedCallback(),this.hasUpdated&&(this.#s(),this.#e())}disconnectedCallback(){this.#a.disconnect(),super.disconnectedCallback()}firstUpdated(){this.#s()}#s(){this.#a.observe(this,{childList:!0,characterData:!0,subtree:!0})}#e=()=>{let t=this.shadowRoot,e=se(t.querySelector("slot:not([name])")),i=se(t.querySelector("slot[name=actions]"));e===this.#i&&i===this.#r||(this.#i=e,this.#r=i,this.requestUpdate())};render(){let t=this.state,e=Oe[t.headingLevel];return bt`<article class="card" part="card" ?data-raised=${t.raised} aria-labelledby=${t.title?"card-title":m}>
   ${t.title?bt`<${e} class="heading" id="card-title" part="heading">${t.title}</${e}>`:m}
   <div class="content" part="body" ?hidden=${!this.#i}><slot @slotchange=${this.#e}></slot></div>
   <div class="actions" part="actions" ?hidden=${!this.#r}><slot name="actions" @slotchange=${this.#e}></slot></div>
  </article>`}};var D=class extends Error{code="invalid_button";constructor(){super("invalid_button"),this.name="ButtonInputError"}};function w(){throw new D}function N(a){let t=["label","variant","size","loading","loadingLabel","iconOnly","pressed"];(typeof a!="object"||a===null||Array.isArray(a)||!Object.hasOwn(a,"label")||Reflect.ownKeys(a).some(l=>typeof l!="string"||!t.includes(l)))&&w();let e=a;function i(l,o,c){let u=e[l]===void 0?c:e[l];return H(u,o,!1)||w(),u}function r(l){let o=e[l]===void 0?!1:e[l];return typeof o!="boolean"&&w(),o}function s(l,o,c){let u=e[l]===void 0?c:e[l];return(typeof u!="string"||!o.includes(u))&&w(),u}let n=e.pressed===void 0?null:e.pressed;return n!==null&&typeof n!="boolean"&&w(),Object.freeze({label:i("label",256,""),variant:s("variant",["primary","neutral","danger","success","warning","plain","outlined","filled"],"neutral"),size:s("size",["small","medium","large","extra-large"],"medium"),loading:r("loading"),loadingLabel:i("loadingLabel",512,"Working\u2026"),iconOnly:r("iconOnly"),pressed:n})}function $t(a){return a!=="button"&&a!=="submit"&&a!=="reset"&&w(),a}function xt(a){return H(a,128,!0)||w(),a}function wt(a){return(typeof a!="string"||a.length>16384||!a.isWellFormed())&&w(),a}var le={fromAttribute:a=>a??""},Pe={fromAttribute:a=>a??"button"};function ce(a){if(typeof a!="boolean")throw new D;return a}var it=class extends v{static formAssociated=!0;static shadowRootOptions={...v.shadowRootOptions,delegatesFocus:!0};static properties={state:{attribute:!1,noAccessor:!0},type:{converter:Pe,noAccessor:!0},name:{converter:le,noAccessor:!0},value:{converter:le,noAccessor:!0},disabled:{type:Boolean,noAccessor:!0},formNoValidate:{attribute:"formnovalidate",type:Boolean,noAccessor:!0}};static get observedAttributes(){return[...super.observedAttributes,"form"]}static styles=A`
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
 `;#n=this.attachInternals();#i=N({label:"Action"});#r="button";#a="";#s="";#e=!1;#p=!1;#f=!1;#o=null;#l=0;#m=!1;#_=!1;#c=!1;#d=!1;#g=t=>this.#b(t,!0);connectedCallback(){if(super.connectedCallback(),this.#l++,this.#o===null){let t=document.createElement("button");t.hidden=!0,t.tabIndex=-1,t.slot="native-submitter",t.setAttribute("aria-hidden","true"),t.addEventListener("click",this.#g),this.#o=t,this.append(t)}this.#t()}disconnectedCallback(){super.disconnectedCallback(),this.#l++}attributeChangedCallback(t,e,i){if(!this.#_){try{t==="type"?$t(i??"button"):t==="name"?xt(i??""):t==="value"&&wt(i??"")}catch(r){throw this.#_=!0,e===null?this.removeAttribute(t):this.setAttribute(t,e),this.#_=!1,r}this.#m=!0,super.attributeChangedCallback(t,e,i),this.#m=!1,t==="form"&&this.#t()}}get state(){return this.#i}set state(t){let e=N(t),i=this.#i;this.#i=e,this.#t(),this.requestUpdate("state",i)}get type(){return this.#r}set type(t){let e=$t(t);e!==this.#r&&(this.#r=e,this.#v("type",e),this.#t(),this.requestUpdate())}get name(){return this.#a}set name(t){let e=xt(t);e!==this.#a&&(this.#a=e,this.#v("name",e),this.#t())}get value(){return this.#s}set value(t){let e=wt(t);e!==this.#s&&(this.#s=e,this.#v("value",e),this.#t())}get disabled(){return this.#e}set disabled(t){let e=ce(t);e!==this.#e&&(this.#e=e,this.toggleAttribute("disabled",e),this.#t(),this.requestUpdate())}get formNoValidate(){return this.#f}set formNoValidate(t){let e=ce(t);e!==this.#f&&(this.#f=e,this.toggleAttribute("formnovalidate",e),this.#t())}get form(){return this.#n.form}get submitter(){return this.#o}get#h(){return this.shadowRoot?.querySelector("button")??null}get#u(){return this.disabled||this.#p||this.state.loading}click(){this.#h?.click()}focus(t){this.#h?.focus(t)}blur(){this.#h?.blur()}formDisabledCallback(t){this.#p=t,this.#t(),this.requestUpdate()}formAssociatedCallback(){this.#t()}#v(t,e){!this.#m&&this.getAttribute(t)!==e&&this.setAttribute(t,e)}#t(){let t=this.#o;if(t===null)return;t.type=this.type,t.name=this.name,t.value=this.value,t.disabled=this.#u,t.formNoValidate=this.formNoValidate;let e=this.getAttribute("form");e===null?t.removeAttribute("form"):t.setAttribute("form",e);let i=this.#h;i!==null&&(i.disabled=this.disabled||this.#p)}#y=()=>{let t=r=>this.shadowRoot.querySelector("slot[name="+r+"]").assignedElements({flatten:!0}).length>0,e=t("leading"),i=t("trailing");(e!==this.#c||i!==this.#d)&&(this.#c=e,this.#d=i,this.requestUpdate())};updated(){this.#t(),this.#y()}#b(t,e=!1){if(!this.isConnected||this.#u){t.preventDefault(),t.stopImmediatePropagation();return}if(t.defaultPrevented)return;let i=this.type,r=this.form,s=this.#l,n=new CustomEvent("ha-press-request",{detail:Object.freeze({type:i}),bubbles:!0,composed:!0,cancelable:!0});if(!this.dispatchEvent(n)){t.preventDefault();return}if(e||i==="button"||r===null)return;let l=this.#o;setTimeout(()=>{t.defaultPrevented||!this.isConnected||s!==this.#l||this.#u||this.form!==r||this.type!==i||l.parentNode!==this||(i==="submit"?HTMLFormElement.prototype.requestSubmit.call(r,l):HTMLFormElement.prototype.reset.call(r))})}render(){let t=this.state;return d`<button part="button" type="button" data-variant=${t.variant} data-size=${t.size} ?data-icon-only=${t.iconOnly} data-leading=${String(this.#c)} data-trailing=${String(this.#d)}
  aria-label=${t.label} aria-busy=${String(t.loading)} aria-disabled=${String(this.#u)} aria-pressed=${t.pressed===null?m:String(t.pressed)} @click=${this.#b}>
  <span class="surface" part="surface"><span class="icon leading" aria-hidden="true" inert ?hidden=${!this.#c}><slot name="leading" @slotchange=${this.#y}></slot></span>
  <span class=${t.iconOnly?"label sr-only":"label"}>${t.label}</span>
  <span class="icon trailing" aria-hidden="true" inert ?hidden=${!this.#d}><slot name="trailing" @slotchange=${this.#y}></slot></span>
  ${t.loading?d`<span class="spinner" part="spinner" aria-hidden="true"><svg focusable="false" fill="none"><circle class="track"></circle><circle class="indicator"></circle></svg></span>`:m}</span>
 </button>${t.loading?d`<span class="sr-only" role="status">${t.loadingLabel}</span>`:m}`}};var rt=a=>a!==null&&typeof a=="object"&&!Array.isArray(a),I=a=>typeof a=="number"&&Number.isFinite(a)&&a!==-9999?a:null,de=a=>{let t=I(a);return t!==null&&t>=0&&t<=100?t:null};function he(a){if(!rt(a)||Object.keys(a).sort().join()!=="devices,forecast")throw Error("comfort_shape");let{devices:t,forecast:e}=a;if(t!==null&&(!Array.isArray(t)||t.length>512))throw Error("comfort_devices");if(e!==null&&!rt(e))throw Error("comfort_forecast");if(t===null&&e===null)throw Error("comfort_empty");let i=t===null?null:t.map(s=>{if(!rt(s))throw Error("comfort_device");return{alias:typeof s.alias=="string"&&s.alias.trim()&&s.alias.length<=128&&!/[\p{C}]/u.test(s.alias)?s.alias.trim():null,temperature:I(s.temperature),humidity:de(s.humidity)}}),r=null;if(e!==null){let s=e.days??[];if(!Array.isArray(s)||s.length>14)throw Error("comfort_days");let n=[];for(let l of s){if(!rt(l))throw Error("comfort_day");if(typeof l.date!="string"||!/^\d{1,4}[-/]\d{1,2}([-/]\d{1,4})?$/.test(l.date))continue;let o=I(l.minTemp),c=I(l.maxTemp);(o!==null||c!==null)&&n.push({date:l.date,minimum:o,maximum:c})}r={temperature:I(e.currentTemp),humidity:de(e.currentHum),days:n}}return{devices:i,forecast:r}}var at=class{constructor(t,e,i=()=>performance.now(),r=()=>Date.now()/1e3){this.send=t,this.changed=e,this.now=i,this.wall=r,this._clearComfort(),this.active=!0,this.selection=null,this.generation=0,this.state={entries:[],selected:null,loading:!1,busy:!1,error:"",notice:""}}dispose(){this.active=!1,this.generation++,this.state.selected=null,this._clearComfort()}async select(t){!this.active||this.state.busy||(this.selection=t||null,this._clearComfort(),this.state.selected=null,this.state.error="",this.state.notice="",await this.refresh())}async refresh(){if(!this.active)return;let t=++this.generation,e=this.selection;this.state.loading=!0,this.changed();try{let i=await this.send({type:"my_verisure/management/catalog",...e?{config_entry_id:e}:{}});if(!this.active||t!==this.generation)return;if(!Array.isArray(i.entries)||(e?i.selected?.entry_id!==e:i.selected!==null))throw Error("catalog_scope");this.state.entries=i.entries,this.state.selected=i.selected,this._comfortAllowed()||this._clearComfort()}catch{this.active&&t===this.generation&&(this.state.selected=null,this._clearComfort(),this.state.error="catalog_unavailable")}finally{this.active&&t===this.generation&&(this.state.loading=!1,this.changed())}}_clearComfort(){this._comfortState="unknown",this._comfortCurrent=null,this._comfortHistory=null}_comfortAllowed(){let t=this.state.selected;return!!t&&t.reason===null&&Array.isArray(t.actions)&&t.actions.includes("get_comfort")}comfortObservation(){let t=this._comfortState==="confirmed"&&this.now()>=this._comfortCurrent.expires?"stale":this._comfortState;return{state:t,current:t==="confirmed"?this._comfortCurrent:null,last_confirmed:t==="confirmed"?null:this._comfortHistory}}async readComfort(){if(!this.active||this.state.busy||this.state.loading)return;if(!this._comfortAllowed()){this._clearComfort(),this.state.error="control_unavailable",this.changed();return}let t=this.selection;this.state.busy=!0,this.state.error="",this.state.notice="pending",this._comfortState="pending",this._comfortCurrent=null,this.changed();try{let e=await this.send({type:"call_service",domain:"my_verisure",service:"get_comfort",service_data:{config_entry_id:t},return_response:!0}),i=he(e?.response);if(await this.refresh(),!this.active)return;if(this.selection!==t||this.state.selected?.entry_id!==t||!this._comfortAllowed()){this._clearComfort(),this.state.error="control_unavailable",this.state.notice="";return}this._comfortCurrent={data:i,observed_at:this.wall(),expires:this.now()+3e5},this._comfortHistory=this._comfortCurrent,this._comfortState="confirmed",this.state.notice="comfort_confirmed"}catch{this.active&&(this._comfortState="unconfirmed",this.state.error="comfort_unavailable",this.state.notice="",await this.refresh())}finally{this.active&&(this.state.busy=!1,this.changed())}}async execute(t,e,i){if(!this.active||this.state.busy||this.state.loading)return;let r=this.state.selected?.devices.find(s=>s.reference===t);if(!r||!r.actions.includes(e)||!Re(e,i)){this.state.error="control_unavailable",this.changed();return}this.state.busy=!0,this.state.error="",this.state.notice="pending",this.changed();try{let s=await this.send({type:"call_service",domain:"my_verisure",service:e,service_data:{device_id:r.device_id,...i},return_response:!0});if(s?.response?.outcome!=="intervention_required"&&!Ne(e,i,s?.response))throw Error("unconfirmed_response");this.active&&(this.state.notice=s?.response?.outcome==="intervention_required"?"intervention_required":e==="get_sensor_modes"?"read_confirmed":"confirmed")}catch{this.active&&(this.state.error="unconfirmed",this.state.notice="")}finally{this.active&&(await this.refresh(),this.state.busy=!1,this.changed())}}};function Ne(a,t,e){if(!e||typeof e!="object"||Array.isArray(e))return!1;let i=Object.keys(e);return a==="rename_device"?i.length===1&&e.alias===t.alias:a==="set_device_chime"?i.length===1&&e.enabled===t.enabled:i.length!==3||!["partial_day","partial_night","total"].every(r=>Object.hasOwn(e,r))?!1:a==="get_sensor_modes"?e.total!==!1&&Object.values(e).every(r=>r===null||typeof r=="boolean"):e.total===!0&&Object.values(e).every(r=>typeof r=="boolean")&&Object.entries(t).every(([r,s])=>e[r]===s)}function Re(a,t){if(!t||typeof t!="object"||Array.isArray(t))return!1;let e=Object.keys(t);switch(a){case"rename_device":return e.length===1&&e[0]==="alias"&&typeof t.alias=="string"&&/^[a-zA-Z0-9 ]{1,11}$/.test(t.alias)&&!!t.alias.trim();case"get_sensor_modes":return e.length===0;case"set_sensor_modes":return e.length>0&&e.every(i=>["partial_day","partial_night"].includes(i)&&typeof t[i]=="boolean");case"set_device_chime":return e.length===1&&e[0]==="enabled"&&typeof t.enabled=="boolean";default:return!1}}var st="config/config_entries/flow",ue={key_rename:["key_alias","key_confirm","key_ref"],key_rename_phone:["phone_id"],key_rename_verify:["otp_code"]},pe={management_disabled:"management_disabled",wifi_installation_unavailable:"protected_unavailable",key_rename_unavailable:"protected_unavailable",key_rename_expired:"protected_expired",key_rename_provider_blocked:"protected_paused"},At=a=>typeof a=="string"&&/^[a-zA-Z0-9_-]{1,128}$/.test(a),nt=class{constructor(t,e,i=()=>performance.now()){this.request=t,this.changed=e,this.now=i,this.active=!0,this.generation=0,this.id=null,this.deadline=0,this.state=this._empty()}_empty(){return{entryId:null,step:null,options:[],busy:!1,error:"",notice:""}}_current(t){return this.active&&t===this.generation}async _delete(t){if(At(t))try{await this.request("DELETE",st+"/"+t)}catch{}}async cancel(t=""){let e=this.id;this.generation++,this.id=null,this.state={...this._empty(),error:t},this.changed(),await this._delete(e)}async dispose(){this.active=!1,await this.cancel()}async tick(){return this.state.entryId&&this.now()>=this.deadline?(await this.cancel("protected_expired"),!0):!1}_adopt(t){if(!t||t.handler!=="my_verisure"||!At(t.flow_id)||this.id!==null&&t.flow_id!==this.id)throw Error("flow_scope");this.id=t.flow_id}async start(t){if(!this.active||this.state.entryId||typeof t!="string"||!t||t.length>128)return;let e=++this.generation;this.deadline=this.now()+3e5,this.state={...this._empty(),entryId:t,busy:!0},this.changed();try{let i=await this.request("POST",st,{handler:"my_verisure",entry_id:t});if(!this._current(e)){await this._delete(i?.flow_id);return}if(At(i?.flow_id)&&(this.id=i.flow_id),this._adopt(i),i.type==="menu"){if(i.step_id!=="installation_management"||!Array.isArray(i.menu_options)||!i.menu_options.includes("key_rename"))throw Error("flow_menu");if(i=await this.request("POST",st+"/"+this.id,{next_step_id:"key_rename"}),!this._current(e))return}this._receive(i,"open")}catch{this._current(e)&&await this.cancel("protected_unconfirmed")}finally{this._current(e)&&(this.state.busy=!1,this.changed())}}_receive(t,e){if(this._adopt(t),t.type==="abort"){let l=t.reason==="key_rename_successful"&&["key_rename","key_rename_verify"].includes(e);this.id=null,this.state={...this._empty(),notice:l?"protected_confirmed":"",error:l?"":Object.hasOwn(pe,t.reason)?pe[t.reason]:"protected_unconfirmed"};return}let i={open:["key_rename"],key_rename:["key_rename","key_rename_phone"],key_rename_phone:["key_rename_verify"],key_rename_verify:["key_rename_verify"]};if(t.type!=="form"||!i[e].includes(t.step_id)||!Array.isArray(t.data_schema))throw Error("flow_step");if(t.data_schema.map(l=>l.name).sort().join()!==ue[t.step_id].join())throw Error("flow_schema");let s=Object.keys(t.errors??{}).length>0;if(e===t.step_id&&!s)throw Error("flow_repeat");let n=[];if(t.step_id!=="key_rename_verify"){let l=t.step_id==="key_rename"?"key_ref":"phone_id";if(n=t.data_schema.find(c=>c.name===l).options,!Array.isArray(n)||!n.length||n.length>512)throw Error("flow_options");let o=new Set;n=n.map(c=>{if(!Array.isArray(c)||c.length!==2||!c.every(u=>typeof u=="string"&&u.length>0&&u.length<=256)||o.has(c[0]))throw Error("flow_options");if(l==="phone_id"&&!/^[•*xX…\s+-]+\d{1,4}$/.test(c[1]))throw Error("unmasked_phone");return o.add(c[0]),[c[0],c[1]]})}else if(t.data_schema[0].selector?.text?.type!=="password")throw Error("private_code_required");this.state.step=t.step_id,this.state.options=n,this.state.error=s?"protected_input_invalid":"",this.state.notice=t.step_id==="key_rename_verify"?"protected_sms_sent":""}_valid(t){if(!t||typeof t!="object"||Array.isArray(t)||Object.keys(t).sort().join()!==ue[this.state.step].join())return!1;if(this.state.step==="key_rename_verify")return typeof t.otp_code=="string"&&/^\d{6}$/.test(t.otp_code);let e=this.state.step==="key_rename"?t.key_ref:t.phone_id;return this.state.options.some(([i])=>i===e)?this.state.step!=="key_rename"||t.key_confirm===!0&&typeof t.key_alias=="string"&&t.key_alias.length<=25&&!!t.key_alias.trim():!1}async submit(t){if(!this.active||this.state.busy||!this.state.step)return;if(this.now()>=this.deadline){await this.tick();return}if(!this._valid(t)){this.state.error="protected_input_invalid",this.changed();return}let e=this.generation,i=this.state.step;this.state.busy=!0,this.state.error="",this.changed();try{let r=await this.request("POST",st+"/"+this.id,t);if(!this._current(e))return;this._receive(r,i)}catch{this._current(e)&&await this.cancel("protected_unconfirmed")}finally{this._current(e)&&(this.state.busy=!1,this.changed())}}};customElements.get("my-verisure-card-v1")||customElements.define("my-verisure-card-v1",class extends et{});customElements.get("my-verisure-button-v1")||customElements.define("my-verisure-button-v1",class extends it{});var Me={en:{installation:"Installation",choose:"Choose an installation",refresh:"Refresh view",devices:"Devices",empty:"No physical devices are available.",alias:"Name in Verisure",save:"Save name",read:"Read participation",day:"Day mode",night:"Night mode",chime:"Contact chime",on:"Enable",off:"Disable",yes:"Enabled",no:"Disabled",unknown:"Not observed",pending:"Waiting for Verisure confirmation",confirmed:"Saved and verified",read_confirmed:"Settings read and verified",intervention_required:"Verification required. Continue through Reconfigure.",unconfirmed:"The result could not be confirmed. Check the current setting before retrying.",catalog_unavailable:"The installation view is unavailable. Refresh to try again.",control_unavailable:"This control is unavailable.",management_disabled:"Installation management is disabled. Enable it in the integration options.",stale:"The installation snapshot is stale. Wait for the next update.",capabilities_unavailable:"Current permissions are unavailable.",inventory_unavailable:"The inventory could not be resolved safely.",restricted:"No supported changes are permitted for this device.",settings:"Integration and protected settings",note:"Device names change in Verisure. Local Home Assistant names and areas are preserved.",history:"Last confirmed",source:"Source",observed:"Observed",state:"State",device_program:"Device program",panel_confirmation:"Panel command confirmation",inventory:"Inventory",unknown_state:"Unknown",stale_state:"Expired",unconfirmed_state:"Unconfirmed",pending_state:"Pending",confirmed_state:"Confirmed",title:"Installation management",comfort:"Comfort and weather",read_comfort:"Read Comfort and weather",comfort_confirmed:"Comfort query received",comfort_unavailable:"Comfort could not be read. Try again explicitly when requests are available.",indoor:"Comfort sensors",outdoor:"Outdoor weather from Verisure",indoor_empty:"Verisure returned no Comfort sensors in this query.",indoor_unknown:"Verisure did not report the Comfort inventory.",weather_unknown:"No outdoor forecast was reported.",temperature:"Temperature",humidity:"Humidity",reading_unknown:"No data",comfort_sensor:"Comfort sensor",query_received:"Query received",sample_time_unknown:"Sensor measurement time was not reported.",comfort_history:"Last successful query",forecast_days:"Daily forecast",forecast_day:"Day",minimum:"Minimum",maximum:"Maximum",menu:"Open sidebar",error:"Action unavailable",keys:"Rename a key or remote",key:"Key or remote",key_alias:"New alias",key_confirm:"Save this alias in Verisure",key_continue:"Continue with this change",phone:"Verification phone",choose_private:"Choose an option",send_sms:"Send SMS",code:"Six-digit SMS code",verify:"Verify and save alias",cancel:"Close private form",protected_note:"Choose the key and confirm its new alias. This private form expires after five minutes. Closing it cannot undo a change already submitted.",protected_sms_sent:"Verisure confirmed sending the SMS. Enter the code to finish this alias change.",protected_confirmed:"Verisure confirmed the alias with a new read.",protected_input_invalid:"Check the selected option, required confirmation and field format.",protected_unconfirmed:"The operation could not be confirmed. Check the current alias before starting again. No automatic retry was made.",protected_unavailable:"Key management is unavailable for this installation.",protected_expired:"This private form expired. Start a new change after checking the current alias.",protected_paused:"Verisure paused requests. Wait before checking the alias or starting again."},es:{installation:"Instalaci\xF3n",choose:"Elige una instalaci\xF3n",refresh:"Actualizar vista",devices:"Dispositivos",empty:"No hay dispositivos f\xEDsicos disponibles.",alias:"Nombre en Verisure",save:"Guardar nombre",read:"Leer participaci\xF3n",day:"Modo d\xEDa",night:"Modo noche",chime:"Timbre del contacto",on:"Activar",off:"Desactivar",yes:"Activado",no:"Desactivado",unknown:"Sin consultar",pending:"Esperando la confirmaci\xF3n de Verisure",confirmed:"Guardado y verificado",read_confirmed:"Ajustes le\xEDdos y verificados",intervention_required:"Se requiere verificaci\xF3n. Contin\xFAa desde Reconfigurar.",unconfirmed:"No se pudo confirmar el resultado. Consulta el ajuste actual antes de reintentar.",catalog_unavailable:"La vista de la instalaci\xF3n no est\xE1 disponible. Actualiza para reintentar.",control_unavailable:"Este control no est\xE1 disponible.",management_disabled:"Gesti\xF3n de la instalaci\xF3n est\xE1 desactivada. Act\xEDvala en las opciones de la integraci\xF3n.",stale:"La informaci\xF3n de la instalaci\xF3n est\xE1 caducada. Espera la pr\xF3xima actualizaci\xF3n.",capabilities_unavailable:"Los permisos actuales no est\xE1n disponibles.",inventory_unavailable:"No se pudo identificar el inventario de forma segura.",restricted:"Este dispositivo no permite cambios compatibles.",settings:"Integraci\xF3n y ajustes protegidos",note:"El nombre cambia en Verisure. Se conservan los nombres y las \xE1reas locales de Home Assistant.",history:"\xDAltima confirmaci\xF3n",source:"Origen",observed:"Observaci\xF3n",state:"Estado",device_program:"Programa del dispositivo",panel_confirmation:"Confirmaci\xF3n del panel",inventory:"Inventario",unknown_state:"Desconocido",stale_state:"Caducado",unconfirmed_state:"Sin confirmar",pending_state:"Pendiente",confirmed_state:"Confirmado",title:"Gesti\xF3n de la instalaci\xF3n",comfort:"Confort y clima",read_comfort:"Consultar Confort y clima",comfort_confirmed:"Consulta de Confort recibida",comfort_unavailable:"No se pudo consultar Confort. Reintenta expresamente cuando las peticiones est\xE9n disponibles.",indoor:"Sensores Confort",outdoor:"Clima exterior de Verisure",indoor_empty:"Verisure no ha devuelto sensores Confort en esta consulta.",indoor_unknown:"Verisure no ha informado del inventario de Confort.",weather_unknown:"No se ha recibido una previsi\xF3n exterior.",temperature:"Temperatura",humidity:"Humedad",reading_unknown:"Sin datos",comfort_sensor:"Sensor Confort",query_received:"Consulta recibida",sample_time_unknown:"Hora de medici\xF3n del sensor no informada.",comfort_history:"\xDAltima consulta correcta",forecast_days:"Previsi\xF3n por d\xEDa",forecast_day:"D\xEDa",minimum:"M\xEDnima",maximum:"M\xE1xima",menu:"Abrir barra lateral",error:"Acci\xF3n no disponible",keys:"Renombrar una llave o mando",key:"Llave o mando",key_alias:"Nuevo alias",key_confirm:"Guardar este alias en Verisure",key_continue:"Continuar con este cambio",phone:"Tel\xE9fono de verificaci\xF3n",choose_private:"Elige una opci\xF3n",send_sms:"Enviar SMS",code:"C\xF3digo SMS de seis d\xEDgitos",verify:"Verificar y guardar alias",cancel:"Cerrar formulario privado",protected_note:"Elige la llave y confirma su nuevo alias. Este formulario privado caduca a los cinco minutos. Cerrarlo no deshace un cambio ya enviado.",protected_sms_sent:"Verisure ha confirmado el env\xEDo del SMS. Introduce el c\xF3digo para terminar este cambio de alias.",protected_confirmed:"Verisure ha confirmado el alias con una lectura nueva.",protected_input_invalid:"Revisa la opci\xF3n elegida, la confirmaci\xF3n y el formato de los campos.",protected_unconfirmed:"No se pudo confirmar la operaci\xF3n. Consulta el alias actual antes de empezar otra vez. No se ha reintentado autom\xE1ticamente.",protected_unavailable:"La gesti\xF3n de llaves no est\xE1 disponible en esta instalaci\xF3n.",protected_expired:"Este formulario privado ha caducado. Consulta el alias actual antes de iniciar otro cambio.",protected_paused:"Verisure ha pausado las peticiones. Espera antes de consultar el alias o empezar otra vez."}},kt=class extends v{static properties={hass:{attribute:!1},narrow:{type:Boolean},panel:{attribute:!1},_revision:{state:!0}};static styles=A`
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
  `;constructor(){super(),this._revision=0,this._controller=null,this._protected=null,this._privateOpen=!1,this._expiryTimer=null,this._timer=null,clearInterval(this._expiryTimer),this._expiryTimer=null,this._protected?.dispose(),this._protected=null,this._privateOpen=!1,this._visibility=()=>{document.hidden||this._refresh()}}connectedCallback(){super.connectedCallback(),document.addEventListener("visibilitychange",this._visibility),this._connect()}disconnectedCallback(){super.disconnectedCallback(),document.removeEventListener("visibilitychange",this._visibility),clearInterval(this._timer),this._timer=null,this._controller?.dispose(),this._controller=null}updated(t){t.has("hass")&&this._connect()}_connect(){!this.isConnected||!this.hass||this._controller||(this._controller=new at(t=>this.hass.callWS(t),()=>{this._revision++}),this._protected=new nt((...t)=>this.hass.callApi(...t),()=>{let t=this._privateOpen;this._privateOpen=!!this._protected?.state.entryId,this._revision++,t&&!this._privateOpen&&this._refresh()}),this._controller.refresh(),this._expiryTimer=setInterval(()=>this._protected.tick(),1e3),this._timer=setInterval(()=>{document.hidden||this._refresh()},15e3))}_refresh(){this.isConnected&&this._controller&&!this._protected?.state.entryId&&!this._controller.state.busy&&!this._controller.state.loading&&this._controller.refresh()}_t(t){return Me[this.hass?.language?.startsWith("es")?"es":"en"][t]??t}_button(t,e,i=!1){return d`<my-verisure-button-v1
      .disabled=${i}
      .state=${N({label:t,variant:"outlined"})}
      @ha-press-request=${e}
    ></my-verisure-button-v1>`}_observation(t,e){let i=t.settings?.[e],r=i?.value,s=typeof r=="boolean"?this._t(r?"yes":"no"):typeof r=="string"?r:this._t("unknown");return d`<span>${s}</span>${i?d`<small
              >${this._t("state")}:
              ${this._t(i.state+"_state")}${i.source?d` · ${this._t("source")}: ${this._t(i.source)}`:""}${this._time(i.observed_at)}</small
            >${i.last_confirmed&&i.state!=="confirmed"?d`<small
                  >${this._t("history")}:
                  ${typeof i.last_confirmed.value=="boolean"?this._t(i.last_confirmed.value?"yes":"no"):i.last_confirmed.value??this._t("unknown")}${this._time(i.last_confirmed.observed_at)}</small
                >`:""}`:""}`}_time(t){return typeof t=="number"?d` · ${new Date(t*1e3).toLocaleString(this.hass?.language)}`:""}_setting(t,e,i,r,s,n){return d`<section class="setting" aria-label=${i}>
      <h3>${i}</h3>
      ${this._observation(t,e)}
      ${t.actions.includes(r)?d`<div class="actions">
            ${[!0,!1].map(l=>this._button(this._t(l?"on":"off")+" \xB7 "+i,()=>this._controller.execute(t.reference,r,{[s]:l}),n))}
          </div>`:""}
    </section>`}_device(t,e){return d`<my-verisure-card-v1
      .state=${P({title:t.alias||t.family,headingLevel:3})}
    >
      <p class="meta">${t.family}</p>
      ${t.actions.includes("rename_device")?d`<form
              @submit=${i=>{i.preventDefault();let r=i.currentTarget.elements.namedItem("alias");this._controller.execute(t.reference,"rename_device",{alias:r.value})}}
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
                .state=${N({label:this._t("save"),variant:"primary"})}
              ></my-verisure-button-v1>
            </form>
            ${t.settings?.alias?this._observation(t,"alias"):""}`:""}
      ${t.actions.includes("get_sensor_modes")?d`<div class="actions">
            ${this._button(this._t("read"),()=>this._controller.execute(t.reference,"get_sensor_modes",{}),e)}
          </div>`:""}
      ${t.actions.includes("get_sensor_modes")||t.actions.includes("set_sensor_modes")?d`${this._setting(t,"partial_day",this._t("day"),"set_sensor_modes","partial_day",e)}${this._setting(t,"partial_night",this._t("night"),"set_sensor_modes","partial_night",e)}`:""}
      ${t.actions.includes("set_device_chime")?this._setting(t,"chime",this._t("chime"),"set_device_chime","enabled",e):""}
      ${t.actions.length?"":d`<p>${this._t("restricted")}</p>`}
    </my-verisure-card-v1>`}_startKeyRename(){let t=this._controller.state;!t.busy&&!t.loading&&!t.selected?.reason&&t.selected?.actions.includes("rename_key")&&this._protected.start(t.selected.entry_id)}_privateSelect(t,e,i,r){return d`<label>${e}<select name=${t} required ?disabled=${r}>
      <option value="">${this._t("choose_private")}</option>
      ${i.map(([s,n])=>d`<option value=${s}>${n}</option>`)}
    </select></label>`}_privateForm(){let t=this._protected?.state;return t?d`
      ${t.error?d`<p class="status error" role="alert">${this._t(t.error)}</p>`:""}
      ${t.notice?d`<p class="status" role="status">${this._t(t.notice)}</p>`:""}
      ${t.entryId?d`<section class="private" aria-label=${this._t("keys")}>
        <h2>${this._t("keys")}</h2><p>${this._t("protected_note")}</p>
        ${t.step?d`<form autocomplete="off" @submit=${e=>{e.preventDefault();let i=e.currentTarget,r=Object.fromEntries(new FormData(i));t.step==="key_rename"&&(r.key_confirm=r.key_confirm==="on"),i.reset(),this._protected.submit(r)}}>
          ${t.step==="key_rename"?d`
            ${this._privateSelect("key_ref",this._t("key"),t.options,t.busy)}
            <label>${this._t("key_alias")}<input name="key_alias" maxlength="25" required ?disabled=${t.busy} /></label>
            <label><input name="key_confirm" type="checkbox" required ?disabled=${t.busy} />${this._t("key_confirm")}</label>
          `:t.step==="key_rename_phone"?this._privateSelect("phone_id",this._t("phone"),t.options,t.busy):d`
            <label>${this._t("code")}<input name="otp_code" type="password" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" minlength="6" maxlength="6" required ?disabled=${t.busy} /></label>
          `}
          <my-verisure-button-v1 type="submit" .disabled=${t.busy} .state=${N({label:this._t(t.step==="key_rename"?"key_continue":t.step==="key_rename_phone"?"send_sms":"verify"),variant:"primary"})}></my-verisure-button-v1>
        </form>`:d`<p role="status">${this._t("pending")}</p>`}
        ${this._button(this._t("cancel"),()=>this._protected.cancel(),t.busy)}
      </section>`:""}
    `:""}_reading(t,e,i){return d`<div><dt>${t}</dt><dd>${typeof e=="number"?e+i:this._t("reading_unknown")}</dd></div>`}_comfortView(t){if(!this._controller?.state.selected?.actions.includes("get_comfort"))return"";let e=this._controller.comfortObservation(),i=e.current??e.last_confirmed,r=i?.data;return d`<section aria-label=${this._t("comfort")}>
      <h2>${this._t("comfort")}</h2>
      ${this._button(this._t("read_comfort"),()=>{this._protected.state.entryId||this._controller.readComfort()},t)}
      ${r?d`<div data-comfort-state=${e.state}>
        ${e.state!=="confirmed"?d`<h3>${this._t("comfort_history")} · ${this._t(e.state+"_state")}</h3>`:""}
        <p><small>${this._t("query_received")}${this._time(i.observed_at)}</small></p>
        <div class="grid">
          <my-verisure-card-v1 .state=${P({title:this._t("indoor"),headingLevel:3})}>
            ${r.devices===null?d`<p>${this._t("indoor_unknown")}</p>`:r.devices.length?d`
              <p><small>${this._t("sample_time_unknown")}</small></p>
              ${r.devices.map((s,n)=>d`<section class="setting" aria-label=${s.alias||this._t("comfort_sensor")+" "+(n+1)}>
                <h4>${s.alias||this._t("comfort_sensor")+" "+(n+1)}</h4>
                <dl class="readings">${this._reading(this._t("temperature"),s.temperature," \xB0C")}${this._reading(this._t("humidity"),s.humidity," %")}</dl>
              </section>`)}
            `:d`<p>${this._t("indoor_empty")}</p>`}
          </my-verisure-card-v1>
          <my-verisure-card-v1 .state=${P({title:this._t("outdoor"),headingLevel:3})}>
            ${r.forecast===null?d`<p>${this._t("weather_unknown")}</p>`:d`
              <dl class="readings">${this._reading(this._t("temperature"),r.forecast.temperature," \xB0C")}${this._reading(this._t("humidity"),r.forecast.humidity," %")}</dl>
              ${r.forecast.days.length?d`<table>
                <caption>${this._t("forecast_days")}</caption>
                <thead><tr><th scope="col">${this._t("forecast_day")}</th><th scope="col">${this._t("minimum")}</th><th scope="col">${this._t("maximum")}</th></tr></thead>
                <tbody>${r.forecast.days.map(s=>d`<tr><th scope="row">${s.date}</th><td>${s.minimum===null?this._t("reading_unknown"):s.minimum+" \xB0C"}</td><td>${s.maximum===null?this._t("reading_unknown"):s.maximum+" \xB0C"}</td></tr>`)}</tbody>
              </table>`:""}
            `}
          </my-verisure-card-v1>
        </div>
      </div>`:""}
    </section>`}render(){let t=this._controller?.state??{entries:[],selected:null,loading:!0,busy:!1,error:"",notice:""},e=!!this._protected?.state.entryId,i=t.busy||t.loading||e;return d`<header>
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
              ?disabled=${t.busy||e}
              @change=${r=>this._controller.select(r.target.value)}
            >
              <option value="">${this._t("choose")}</option>
              ${t.entries.map(r=>d`<option
                    value=${r.entry_id}
                    ?disabled=${!r.ready}
                  >
                    ${r.title}
                  </option>`)}
            </select></label
          >${this._button(this._t("refresh"),()=>this._refresh(),i)}
        </div>
        <a href="/config/integrations/integration/my_verisure"
          >${this._t("settings")}</a
        >
        ${t.selected?.actions.includes("rename_key")?d`<div class="actions">
          ${this._button(this._t("keys"),()=>this._startKeyRename(),i)}
        </div>`:""}
        ${this._privateForm()}
        ${t.error?d`<p class="status error" role="alert">
              ${this._t(t.error)}
            </p>`:""}
        ${t.notice?d`<p class="status" role="status">${this._t(t.notice)}</p>`:""}
        ${t.selected?.reason?d`<p class="status" role="status">
              ${this._t(t.selected.reason)}
            </p>`:""}
        ${this._comfortView(i)}
        ${t.selected?d`<h2>${this._t("devices")}</h2>
              ${t.selected.devices.length?"":d`<p>${this._t("empty")}</p>`}
              <div class="grid">
                ${ee(t.selected.devices,r=>t.selected.entry_id+r.reference,r=>this._device(r,i))}
              </div>`:""}
      </main>`}};customElements.get("my-verisure-panel")||customElements.define("my-verisure-panel",kt);
