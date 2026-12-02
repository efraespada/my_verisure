/**
 * @license
 * Copyright 2019 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var I=globalThis,B=I.ShadowRoot&&(I.ShadyCSS===void 0||I.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,ne=Symbol(),ke=new WeakMap,U=class{constructor(e,t,i){if(this._$cssResult$=!0,i!==ne)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=e,this.t=t}get styleSheet(){let e=this.o,t=this.t;if(B&&e===void 0){let i=t!==void 0&&t.length===1;i&&(e=ke.get(t)),e===void 0&&((this.o=e=new CSSStyleSheet).replaceSync(this.cssText),i&&ke.set(t,e))}return e}toString(){return this.cssText}},Ee=a=>new U(typeof a=="string"?a:a+"",void 0,ne),w=(a,...e)=>{let t=a.length===1?a[0]:e.reduce((i,r,s)=>i+(n=>{if(n._$cssResult$===!0)return n.cssText;if(typeof n=="number")return n;throw Error("Value passed to 'css' function must be a 'css' function result: "+n+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(r)+a[s+1],a[0]);return new U(t,a,ne)},Se=(a,e)=>{if(B)a.adoptedStyleSheets=e.map(t=>t instanceof CSSStyleSheet?t:t.styleSheet);else for(let t of e){let i=document.createElement("style"),r=I.litNonce;r!==void 0&&i.setAttribute("nonce",r),i.textContent=t.cssText,a.appendChild(i)}},oe=B?a=>a:a=>a instanceof CSSStyleSheet?(e=>{let t="";for(let i of e.cssRules)t+=i.cssText;return Ee(t)})(a):a;/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var{is:dt,defineProperty:ht,getOwnPropertyDescriptor:ut,getOwnPropertyNames:pt,getOwnPropertySymbols:ft,getPrototypeOf:mt}=Object,W=globalThis,Ce=W.trustedTypes,vt=Ce?Ce.emptyScript:"",_t=W.reactiveElementPolyfillSupport,L=(a,e)=>a,le={toAttribute(a,e){switch(e){case Boolean:a=a?vt:null;break;case Object:case Array:a=a==null?a:JSON.stringify(a)}return a},fromAttribute(a,e){let t=a;switch(e){case Boolean:t=a!==null;break;case Number:t=a===null?null:Number(a);break;case Object:case Array:try{t=JSON.parse(a)}catch{t=null}}return t}},Oe=(a,e)=>!dt(a,e),Te={attribute:!0,type:String,converter:le,reflect:!1,useDefault:!1,hasChanged:Oe};Symbol.metadata??=Symbol("metadata"),W.litPropertyMetadata??=new WeakMap;var y=class extends HTMLElement{static addInitializer(e){this._$Ei(),(this.l??=[]).push(e)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(e,t=Te){if(t.state&&(t.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(e)&&((t=Object.create(t)).wrapped=!0),this.elementProperties.set(e,t),!t.noAccessor){let i=Symbol(),r=this.getPropertyDescriptor(e,i,t);r!==void 0&&ht(this.prototype,e,r)}}static getPropertyDescriptor(e,t,i){let{get:r,set:s}=ut(this.prototype,e)??{get(){return this[t]},set(n){this[t]=n}};return{get:r,set(n){let l=r?.call(this);s?.call(this,n),this.requestUpdate(e,l,i)},configurable:!0,enumerable:!0}}static getPropertyOptions(e){return this.elementProperties.get(e)??Te}static _$Ei(){if(this.hasOwnProperty(L("elementProperties")))return;let e=mt(this);e.finalize(),e.l!==void 0&&(this.l=[...e.l]),this.elementProperties=new Map(e.elementProperties)}static finalize(){if(this.hasOwnProperty(L("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(L("properties"))){let t=this.properties,i=[...pt(t),...ft(t)];for(let r of i)this.createProperty(r,t[r])}let e=this[Symbol.metadata];if(e!==null){let t=litPropertyMetadata.get(e);if(t!==void 0)for(let[i,r]of t)this.elementProperties.set(i,r)}this._$Eh=new Map;for(let[t,i]of this.elementProperties){let r=this._$Eu(t,i);r!==void 0&&this._$Eh.set(r,t)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(e){let t=[];if(Array.isArray(e)){let i=new Set(e.flat(1/0).reverse());for(let r of i)t.unshift(oe(r))}else e!==void 0&&t.push(oe(e));return t}static _$Eu(e,t){let i=t.attribute;return i===!1?void 0:typeof i=="string"?i:typeof e=="string"?e.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(e=>this.enableUpdating=e),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(e=>e(this))}addController(e){(this._$EO??=new Set).add(e),this.renderRoot!==void 0&&this.isConnected&&e.hostConnected?.()}removeController(e){this._$EO?.delete(e)}_$E_(){let e=new Map,t=this.constructor.elementProperties;for(let i of t.keys())this.hasOwnProperty(i)&&(e.set(i,this[i]),delete this[i]);e.size>0&&(this._$Ep=e)}createRenderRoot(){let e=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return Se(e,this.constructor.elementStyles),e}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(e=>e.hostConnected?.())}enableUpdating(e){}disconnectedCallback(){this._$EO?.forEach(e=>e.hostDisconnected?.())}attributeChangedCallback(e,t,i){this._$AK(e,i)}_$ET(e,t){let i=this.constructor.elementProperties.get(e),r=this.constructor._$Eu(e,i);if(r!==void 0&&i.reflect===!0){let s=(i.converter?.toAttribute!==void 0?i.converter:le).toAttribute(t,i.type);this._$Em=e,s==null?this.removeAttribute(r):this.setAttribute(r,s),this._$Em=null}}_$AK(e,t){let i=this.constructor,r=i._$Eh.get(e);if(r!==void 0&&this._$Em!==r){let s=i.getPropertyOptions(r),n=typeof s.converter=="function"?{fromAttribute:s.converter}:s.converter?.fromAttribute!==void 0?s.converter:le;this._$Em=r;let l=n.fromAttribute(t,s.type);this[r]=l??this._$Ej?.get(r)??l,this._$Em=null}}requestUpdate(e,t,i,r=!1,s){if(e!==void 0){let n=this.constructor;if(r===!1&&(s=this[e]),i??=n.getPropertyOptions(e),!((i.hasChanged??Oe)(s,t)||i.useDefault&&i.reflect&&s===this._$Ej?.get(e)&&!this.hasAttribute(n._$Eu(e,i))))return;this.C(e,t,i)}this.isUpdatePending===!1&&(this._$ES=this._$EP())}C(e,t,{useDefault:i,reflect:r,wrapped:s},n){i&&!(this._$Ej??=new Map).has(e)&&(this._$Ej.set(e,n??t??this[e]),s!==!0||n!==void 0)||(this._$AL.has(e)||(this.hasUpdated||i||(t=void 0),this._$AL.set(e,t)),r===!0&&this._$Em!==e&&(this._$Eq??=new Set).add(e))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(t){Promise.reject(t)}let e=this.scheduleUpdate();return e!=null&&await e,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(let[r,s]of this._$Ep)this[r]=s;this._$Ep=void 0}let i=this.constructor.elementProperties;if(i.size>0)for(let[r,s]of i){let{wrapped:n}=s,l=this[r];n!==!0||this._$AL.has(r)||l===void 0||this.C(r,void 0,s,l)}}let e=!1,t=this._$AL;try{e=this.shouldUpdate(t),e?(this.willUpdate(t),this._$EO?.forEach(i=>i.hostUpdate?.()),this.update(t)):this._$EM()}catch(i){throw e=!1,this._$EM(),i}e&&this._$AE(t)}willUpdate(e){}_$AE(e){this._$EO?.forEach(t=>t.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(e)),this.updated(e)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(e){return!0}update(e){this._$Eq&&=this._$Eq.forEach(t=>this._$ET(t,this[t])),this._$EM()}updated(e){}firstUpdated(e){}};y.elementStyles=[],y.shadowRootOptions={mode:"open"},y[L("elementProperties")]=new Map,y[L("finalized")]=new Map,_t?.({ReactiveElement:y}),(W.reactiveElementVersions??=[]).push("2.1.2");/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var de=globalThis,Pe=a=>a,K=de.trustedTypes,Re=K?K.createPolicy("lit-html",{createHTML:a=>a}):void 0,he="$lit$",g=`lit$${Math.random().toFixed(9).slice(2)}$`,ue="?"+g,bt=`<${ue}>`,S=document,j=()=>S.createComment(""),z=a=>a===null||typeof a!="object"&&typeof a!="function",pe=Array.isArray,ze=a=>pe(a)||typeof a?.[Symbol.iterator]=="function",ce=`[ 	
\f\r]`,M=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,Ne=/-->/g,Ue=/>/g,k=RegExp(`>|${ce}(?:([^\\s"'>=/]+)(${ce}*=${ce}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`,"g"),Le=/'/g,Me=/"/g,qe=/^(?:script|style|textarea|title)$/i,fe=a=>(e,...t)=>({_$litType$:a,strings:e,values:t}),h=fe(1),De=fe(2),He=fe(3),$=Symbol.for("lit-noChange"),m=Symbol.for("lit-nothing"),je=new WeakMap,E=S.createTreeWalker(S,129);function Ve(a,e){if(!pe(a)||!a.hasOwnProperty("raw"))throw Error("invalid template strings array");return Re!==void 0?Re.createHTML(e):e}var Ie=(a,e)=>{let t=a.length-1,i=[],r,s=e===2?"<svg>":e===3?"<math>":"",n=M;for(let l=0;l<t;l++){let o=a[l],c,u,d=-1,f=0;for(;f<o.length&&(n.lastIndex=f,u=n.exec(o),u!==null);)f=n.lastIndex,n===M?u[1]==="!--"?n=Ne:u[1]!==void 0?n=Ue:u[2]!==void 0?(qe.test(u[2])&&(r=RegExp("</"+u[2],"g")),n=k):u[3]!==void 0&&(n=k):n===k?u[0]===">"?(n=r??M,d=-1):u[1]===void 0?d=-2:(d=n.lastIndex-u[2].length,c=u[1],n=u[3]===void 0?k:u[3]==='"'?Me:Le):n===Me||n===Le?n=k:n===Ne||n===Ue?n=M:(n=k,r=void 0);let p=n===k&&a[l+1].startsWith("/>")?" ":"";s+=n===M?o+bt:d>=0?(i.push(c),o.slice(0,d)+he+o.slice(d)+g+p):o+g+(d===-2?l:p)}return[Ve(a,s+(a[t]||"<?>")+(e===2?"</svg>":e===3?"</math>":"")),i]},q=class a{constructor({strings:e,_$litType$:t},i){let r;this.parts=[];let s=0,n=0,l=e.length-1,o=this.parts,[c,u]=Ie(e,t);if(this.el=a.createElement(c,i),E.currentNode=this.el.content,t===2||t===3){let d=this.el.content.firstChild;d.replaceWith(...d.childNodes)}for(;(r=E.nextNode())!==null&&o.length<l;){if(r.nodeType===1){if(r.hasAttributes())for(let d of r.getAttributeNames())if(d.endsWith(he)){let f=u[n++],p=r.getAttribute(d).split(g),v=/([.?@])?(.*)/.exec(f);o.push({type:1,index:s,name:v[2],strings:p,ctor:v[1]==="."?G:v[1]==="?"?Z:v[1]==="@"?J:T}),r.removeAttribute(d)}else d.startsWith(g)&&(o.push({type:6,index:s}),r.removeAttribute(d));if(qe.test(r.tagName)){let d=r.textContent.split(g),f=d.length-1;if(f>0){r.textContent=K?K.emptyScript:"";for(let p=0;p<f;p++)r.append(d[p],j()),E.nextNode(),o.push({type:2,index:++s});r.append(d[f],j())}}}else if(r.nodeType===8)if(r.data===ue)o.push({type:2,index:s});else{let d=-1;for(;(d=r.data.indexOf(g,d+1))!==-1;)o.push({type:7,index:s}),d+=g.length-1}s++}}static createElement(e,t){let i=S.createElement("template");return i.innerHTML=e,i}};function C(a,e,t=a,i){if(e===$)return e;let r=i!==void 0?t._$Co?.[i]:t._$Cl,s=z(e)?void 0:e._$litDirective$;return r?.constructor!==s&&(r?._$AO?.(!1),s===void 0?r=void 0:(r=new s(a),r._$AT(a,t,i)),i!==void 0?(t._$Co??=[])[i]=r:t._$Cl=r),r!==void 0&&(e=C(a,r._$AS(a,e.values),r,i)),e}var F=class{constructor(e,t){this._$AV=[],this._$AN=void 0,this._$AD=e,this._$AM=t}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(e){let{el:{content:t},parts:i}=this._$AD,r=(e?.creationScope??S).importNode(t,!0);E.currentNode=r;let s=E.nextNode(),n=0,l=0,o=i[0];for(;o!==void 0;){if(n===o.index){let c;o.type===2?c=new R(s,s.nextSibling,this,e):o.type===1?c=new o.ctor(s,o.name,o.strings,this,e):o.type===6&&(c=new Q(s,this,e)),this._$AV.push(c),o=i[++l]}n!==o?.index&&(s=E.nextNode(),n++)}return E.currentNode=S,r}p(e){let t=0;for(let i of this._$AV)i!==void 0&&(i.strings!==void 0?(i._$AI(e,i,t),t+=i.strings.length-2):i._$AI(e[t])),t++}},R=class a{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(e,t,i,r){this.type=2,this._$AH=m,this._$AN=void 0,this._$AA=e,this._$AB=t,this._$AM=i,this.options=r,this._$Cv=r?.isConnected??!0}get parentNode(){let e=this._$AA.parentNode,t=this._$AM;return t!==void 0&&e?.nodeType===11&&(e=t.parentNode),e}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(e,t=this){e=C(this,e,t),z(e)?e===m||e==null||e===""?(this._$AH!==m&&this._$AR(),this._$AH=m):e!==this._$AH&&e!==$&&this._(e):e._$litType$!==void 0?this.$(e):e.nodeType!==void 0?this.T(e):ze(e)?this.k(e):this._(e)}O(e){return this._$AA.parentNode.insertBefore(e,this._$AB)}T(e){this._$AH!==e&&(this._$AR(),this._$AH=this.O(e))}_(e){this._$AH!==m&&z(this._$AH)?this._$AA.nextSibling.data=e:this.T(S.createTextNode(e)),this._$AH=e}$(e){let{values:t,_$litType$:i}=e,r=typeof i=="number"?this._$AC(e):(i.el===void 0&&(i.el=q.createElement(Ve(i.h,i.h[0]),this.options)),i);if(this._$AH?._$AD===r)this._$AH.p(t);else{let s=new F(r,this),n=s.u(this.options);s.p(t),this.T(n),this._$AH=s}}_$AC(e){let t=je.get(e.strings);return t===void 0&&je.set(e.strings,t=new q(e)),t}k(e){pe(this._$AH)||(this._$AH=[],this._$AR());let t=this._$AH,i,r=0;for(let s of e)r===t.length?t.push(i=new a(this.O(j()),this.O(j()),this,this.options)):i=t[r],i._$AI(s),r++;r<t.length&&(this._$AR(i&&i._$AB.nextSibling,r),t.length=r)}_$AR(e=this._$AA.nextSibling,t){for(this._$AP?.(!1,!0,t);e!==this._$AB;){let i=Pe(e).nextSibling;Pe(e).remove(),e=i}}setConnected(e){this._$AM===void 0&&(this._$Cv=e,this._$AP?.(e))}},T=class{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(e,t,i,r,s){this.type=1,this._$AH=m,this._$AN=void 0,this.element=e,this.name=t,this._$AM=r,this.options=s,i.length>2||i[0]!==""||i[1]!==""?(this._$AH=Array(i.length-1).fill(new String),this.strings=i):this._$AH=m}_$AI(e,t=this,i,r){let s=this.strings,n=!1;if(s===void 0)e=C(this,e,t,0),n=!z(e)||e!==this._$AH&&e!==$,n&&(this._$AH=e);else{let l=e,o,c;for(e=s[0],o=0;o<s.length-1;o++)c=C(this,l[i+o],t,o),c===$&&(c=this._$AH[o]),n||=!z(c)||c!==this._$AH[o],c===m?e=m:e!==m&&(e+=(c??"")+s[o+1]),this._$AH[o]=c}n&&!r&&this.j(e)}j(e){e===m?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,e??"")}},G=class extends T{constructor(){super(...arguments),this.type=3}j(e){this.element[this.name]=e===m?void 0:e}},Z=class extends T{constructor(){super(...arguments),this.type=4}j(e){this.element.toggleAttribute(this.name,!!e&&e!==m)}},J=class extends T{constructor(e,t,i,r,s){super(e,t,i,r,s),this.type=5}_$AI(e,t=this){if((e=C(this,e,t,0)??m)===$)return;let i=this._$AH,r=e===m&&i!==m||e.capture!==i.capture||e.once!==i.once||e.passive!==i.passive,s=e!==m&&(i===m||r);r&&this.element.removeEventListener(this.name,this,i),s&&this.element.addEventListener(this.name,this,e),this._$AH=e}handleEvent(e){typeof this._$AH=="function"?this._$AH.call(this.options?.host??this.element,e):this._$AH.handleEvent(e)}},Q=class{constructor(e,t,i){this.element=e,this.type=6,this._$AN=void 0,this._$AM=t,this.options=i}get _$AU(){return this._$AM._$AU}_$AI(e){C(this,e)}},Be={M:he,P:g,A:ue,C:1,L:Ie,R:F,D:ze,V:C,I:R,H:T,N:Z,U:J,B:G,F:Q},yt=de.litHtmlPolyfillSupport;yt?.(q,R),(de.litHtmlVersions??=[]).push("3.3.3");var We=(a,e,t)=>{let i=t?.renderBefore??e,r=i._$litPart$;if(r===void 0){let s=t?.renderBefore??null;i._$litPart$=r=new R(e.insertBefore(j(),s),s,void 0,t??{})}return r._$AI(a),r};/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var me=globalThis,_=class extends y{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){let e=super.createRenderRoot();return this.renderOptions.renderBefore??=e.firstChild,e}update(e){let t=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(e),this._$Do=We(t,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return $}};_._$litElement$=!0,_.finalized=!0,me.litElementHydrateSupport?.({LitElement:_});var gt=me.litElementPolyfillSupport;gt?.({LitElement:_});(me.litElementVersions??=[]).push("4.2.2");/**
 * @license
 * Copyright 2022 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 *//**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var Ke={ATTRIBUTE:1,CHILD:2,PROPERTY:3,BOOLEAN_ATTRIBUTE:4,EVENT:5,ELEMENT:6},Fe=a=>(...e)=>({_$litDirective$:a,values:e}),X=class{constructor(e){}get _$AU(){return this._$AM._$AU}_$AT(e,t,i){this._$Ct=e,this._$AM=t,this._$Ci=i}_$AS(e,t){return this.update(e,t)}update(e,t){return this.render(...t)}};/**
 * @license
 * Copyright 2020 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var{I:$t}=Be,Ge=a=>a;var Ze=()=>document.createComment(""),N=(a,e,t)=>{let i=a._$AA.parentNode,r=e===void 0?a._$AB:e._$AA;if(t===void 0){let s=i.insertBefore(Ze(),r),n=i.insertBefore(Ze(),r);t=new $t(s,n,a,a.options)}else{let s=t._$AB.nextSibling,n=t._$AM,l=n!==a;if(l){let o;t._$AQ?.(a),t._$AM=a,t._$AP!==void 0&&(o=a._$AU)!==n._$AU&&t._$AP(o)}if(s!==r||l){let o=t._$AA;for(;o!==s;){let c=Ge(o).nextSibling;Ge(i).insertBefore(o,r),o=c}}}return t},x=(a,e,t=a)=>(a._$AI(e,t),a),xt={},Je=(a,e=xt)=>a._$AH=e,Qe=a=>a._$AH,Y=a=>{a._$AR(),a._$AA.remove()};/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var Xe=(a,e,t)=>{let i=new Map;for(let r=e;r<=t;r++)i.set(a[r],r);return i},Ye=Fe(class extends X{constructor(a){if(super(a),a.type!==Ke.CHILD)throw Error("repeat() can only be used in text expressions")}dt(a,e,t){let i;t===void 0?t=e:e!==void 0&&(i=e);let r=[],s=[],n=0;for(let l of a)r[n]=i?i(l,n):n,s[n]=t(l,n),n++;return{values:s,keys:r}}render(a,e,t){return this.dt(a,e,t).values}update(a,[e,t,i]){let r=Qe(a),{values:s,keys:n}=this.dt(e,t,i);if(!Array.isArray(r))return this.ut=n,s;let l=this.ut??=[],o=[],c,u,d=0,f=r.length-1,p=0,v=s.length-1;for(;d<=f&&p<=v;)if(r[d]===null)d++;else if(r[f]===null)f--;else if(l[d]===n[p])o[p]=x(r[d],s[p]),d++,p++;else if(l[f]===n[v])o[v]=x(r[f],s[v]),f--,v--;else if(l[d]===n[v])o[v]=x(r[d],s[v]),N(a,o[v+1],r[d]),d++,v--;else if(l[f]===n[p])o[p]=x(r[f],s[p]),N(a,r[d],r[f]),f--,p++;else if(c===void 0&&(c=Xe(n,p,v),u=Xe(l,d,f)),c.has(l[d]))if(c.has(l[f])){let b=u.get(n[p]),se=b!==void 0?r[b]:null;if(se===null){let we=N(a,r[d]);x(we,s[p]),o[p]=we}else o[p]=x(se,s[p]),N(a,r[d],se),r[b]=null;p++}else Y(r[f]),f--;else Y(r[d]),d++;for(;p<=v;){let b=N(a,o[v+1]);x(b,s[p]),o[p++]=b}for(;d<=f;){let b=r[d++];b!==null&&Y(b)}return this.ut=n,Je(a,o),$}});/**
 * @license
 * Copyright 2020 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */var tt=Symbol.for(""),At=a=>{if(a?.r===tt)return a?._$litStatic$};var O=(a,...e)=>({_$litStatic$:e.reduce((t,i,r)=>t+(s=>{if(s._$litStatic$!==void 0)return s._$litStatic$;throw Error(`Value passed to 'literal' function must be a 'literal' result: ${s}. Use 'unsafeStatic' to pass non-literal values, but
            take care to ensure page security.`)})(i)+a[r+1],a[0]),r:tt}),et=new Map,ve=a=>(e,...t)=>{let i=t.length,r,s,n=[],l=[],o,c=0,u=!1;for(;c<i;){for(o=e[c];c<i&&(s=t[c],(r=At(s))!==void 0);)o+=r+e[++c],u=!0;c!==i&&l.push(s),n.push(o),c++}if(c===i&&n.push(e[i]),u){let d=n.join("$$lit$$");(e=et.get(d))===void 0&&(n.raw=n,et.set(d,e=n)),t=l}return a(e,...t)},_e=ve(h),ai=ve(De),si=ve(He);function D(a,e,t=!1){return typeof a!="string"||!a.trim()&&!(t&&a==="")||Array.from(a).length>e?!1:!/[\u0000-\u001f\u007f-\u009f\ud800-\udfff]/u.test(a)}var be=class extends Error{code="invalid_card";constructor(){super("invalid_card"),this.name="CardInputError"}},wt=[1,2,3,4,5,6],kt=["title","headingLevel","raised"];function it(){throw new be}function H(a){(typeof a!="object"||a===null||Array.isArray(a)||Reflect.ownKeys(a).some(s=>typeof s!="string"||!kt.includes(s)))&&it();let e=a,t=e.title===void 0?"":e.title,i=e.headingLevel===void 0?2:e.headingLevel,r=e.raised===void 0?!1:e.raised;return(!D(t,256,!0)||typeof i!="number"||!wt.includes(i)||typeof r!="boolean")&&it(),Object.freeze({title:t,headingLevel:i,raised:r})}var Et={1:O`h1`,2:O`h2`,3:O`h3`,4:O`h4`,5:O`h5`,6:O`h6`},at="[data-vyp-ha-card-projection]";function st(a){return a instanceof Text?a.data.trim()!=="":a instanceof Element&&(!a.matches(at)||Array.from(a.childNodes).some(st))}function rt(a){return a.assignedNodes({flatten:!0}).some(st)}var ee=class extends _{static properties={state:{attribute:!1,noAccessor:!0}};static styles=w`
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
 `;#n=H({});#i=!1;#r=!1;#a=new MutationObserver(e=>{let t=this.querySelector(":scope > [slot=actions]"+at);e.some(({target:i})=>i.parentNode===this||t?.contains(i))&&this.#t()});get state(){return this.#n}set state(e){let t=H(e),i=this.#n;this.#n=t,this.requestUpdate("state",i)}connectedCallback(){super.connectedCallback(),this.hasUpdated&&(this.#s(),this.#t())}disconnectedCallback(){this.#a.disconnect(),super.disconnectedCallback()}firstUpdated(){this.#s()}#s(){this.#a.observe(this,{childList:!0,characterData:!0,subtree:!0})}#t=()=>{let e=this.shadowRoot,t=rt(e.querySelector("slot:not([name])")),i=rt(e.querySelector("slot[name=actions]"));t===this.#i&&i===this.#r||(this.#i=t,this.#r=i,this.requestUpdate())};render(){let e=this.state,t=Et[e.headingLevel];return _e`<article class="card" part="card" ?data-raised=${e.raised} aria-labelledby=${e.title?"card-title":m}>
   ${e.title?_e`<${t} class="heading" id="card-title" part="heading">${e.title}</${t}>`:m}
   <div class="content" part="body" ?hidden=${!this.#i}><slot @slotchange=${this.#t}></slot></div>
   <div class="actions" part="actions" ?hidden=${!this.#r}><slot name="actions" @slotchange=${this.#t}></slot></div>
  </article>`}};var V=class extends Error{code="invalid_button";constructor(){super("invalid_button"),this.name="ButtonInputError"}};function A(){throw new V}function P(a){let e=["label","variant","size","loading","loadingLabel","iconOnly","pressed"];(typeof a!="object"||a===null||Array.isArray(a)||!Object.hasOwn(a,"label")||Reflect.ownKeys(a).some(l=>typeof l!="string"||!e.includes(l)))&&A();let t=a;function i(l,o,c){let u=t[l]===void 0?c:t[l];return D(u,o,!1)||A(),u}function r(l){let o=t[l]===void 0?!1:t[l];return typeof o!="boolean"&&A(),o}function s(l,o,c){let u=t[l]===void 0?c:t[l];return(typeof u!="string"||!o.includes(u))&&A(),u}let n=t.pressed===void 0?null:t.pressed;return n!==null&&typeof n!="boolean"&&A(),Object.freeze({label:i("label",256,""),variant:s("variant",["primary","neutral","danger","success","warning","plain","outlined","filled"],"neutral"),size:s("size",["small","medium","large","extra-large"],"medium"),loading:r("loading"),loadingLabel:i("loadingLabel",512,"Working\u2026"),iconOnly:r("iconOnly"),pressed:n})}function ye(a){return a!=="button"&&a!=="submit"&&a!=="reset"&&A(),a}function ge(a){return D(a,128,!0)||A(),a}function $e(a){return(typeof a!="string"||a.length>16384||!a.isWellFormed())&&A(),a}var nt={fromAttribute:a=>a??""},St={fromAttribute:a=>a??"button"};function ot(a){if(typeof a!="boolean")throw new V;return a}var te=class extends _{static formAssociated=!0;static shadowRootOptions={..._.shadowRootOptions,delegatesFocus:!0};static properties={state:{attribute:!1,noAccessor:!0},type:{converter:St,noAccessor:!0},name:{converter:nt,noAccessor:!0},value:{converter:nt,noAccessor:!0},disabled:{type:Boolean,noAccessor:!0},formNoValidate:{attribute:"formnovalidate",type:Boolean,noAccessor:!0}};static get observedAttributes(){return[...super.observedAttributes,"form"]}static styles=w`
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
 `;#n=this.attachInternals();#i=P({label:"Action"});#r="button";#a="";#s="";#t=!1;#p=!1;#f=!1;#o=null;#l=0;#m=!1;#v=!1;#c=!1;#d=!1;#g=e=>this.#y(e,!0);connectedCallback(){if(super.connectedCallback(),this.#l++,this.#o===null){let e=document.createElement("button");e.hidden=!0,e.tabIndex=-1,e.slot="native-submitter",e.setAttribute("aria-hidden","true"),e.addEventListener("click",this.#g),this.#o=e,this.append(e)}this.#e()}disconnectedCallback(){super.disconnectedCallback(),this.#l++}attributeChangedCallback(e,t,i){if(!this.#v){try{e==="type"?ye(i??"button"):e==="name"?ge(i??""):e==="value"&&$e(i??"")}catch(r){throw this.#v=!0,t===null?this.removeAttribute(e):this.setAttribute(e,t),this.#v=!1,r}this.#m=!0,super.attributeChangedCallback(e,t,i),this.#m=!1,e==="form"&&this.#e()}}get state(){return this.#i}set state(e){let t=P(e),i=this.#i;this.#i=t,this.#e(),this.requestUpdate("state",i)}get type(){return this.#r}set type(e){let t=ye(e);t!==this.#r&&(this.#r=t,this.#_("type",t),this.#e(),this.requestUpdate())}get name(){return this.#a}set name(e){let t=ge(e);t!==this.#a&&(this.#a=t,this.#_("name",t),this.#e())}get value(){return this.#s}set value(e){let t=$e(e);t!==this.#s&&(this.#s=t,this.#_("value",t),this.#e())}get disabled(){return this.#t}set disabled(e){let t=ot(e);t!==this.#t&&(this.#t=t,this.toggleAttribute("disabled",t),this.#e(),this.requestUpdate())}get formNoValidate(){return this.#f}set formNoValidate(e){let t=ot(e);t!==this.#f&&(this.#f=t,this.toggleAttribute("formnovalidate",t),this.#e())}get form(){return this.#n.form}get submitter(){return this.#o}get#h(){return this.shadowRoot?.querySelector("button")??null}get#u(){return this.disabled||this.#p||this.state.loading}click(){this.#h?.click()}focus(e){this.#h?.focus(e)}blur(){this.#h?.blur()}formDisabledCallback(e){this.#p=e,this.#e(),this.requestUpdate()}formAssociatedCallback(){this.#e()}#_(e,t){!this.#m&&this.getAttribute(e)!==t&&this.setAttribute(e,t)}#e(){let e=this.#o;if(e===null)return;e.type=this.type,e.name=this.name,e.value=this.value,e.disabled=this.#u,e.formNoValidate=this.formNoValidate;let t=this.getAttribute("form");t===null?e.removeAttribute("form"):e.setAttribute("form",t);let i=this.#h;i!==null&&(i.disabled=this.disabled||this.#p)}#b=()=>{let e=r=>this.shadowRoot.querySelector("slot[name="+r+"]").assignedElements({flatten:!0}).length>0,t=e("leading"),i=e("trailing");(t!==this.#c||i!==this.#d)&&(this.#c=t,this.#d=i,this.requestUpdate())};updated(){this.#e(),this.#b()}#y(e,t=!1){if(!this.isConnected||this.#u){e.preventDefault(),e.stopImmediatePropagation();return}if(e.defaultPrevented)return;let i=this.type,r=this.form,s=this.#l,n=new CustomEvent("ha-press-request",{detail:Object.freeze({type:i}),bubbles:!0,composed:!0,cancelable:!0});if(!this.dispatchEvent(n)){e.preventDefault();return}if(t||i==="button"||r===null)return;let l=this.#o;setTimeout(()=>{e.defaultPrevented||!this.isConnected||s!==this.#l||this.#u||this.form!==r||this.type!==i||l.parentNode!==this||(i==="submit"?HTMLFormElement.prototype.requestSubmit.call(r,l):HTMLFormElement.prototype.reset.call(r))})}render(){let e=this.state;return h`<button part="button" type="button" data-variant=${e.variant} data-size=${e.size} ?data-icon-only=${e.iconOnly} data-leading=${String(this.#c)} data-trailing=${String(this.#d)}
  aria-label=${e.label} aria-busy=${String(e.loading)} aria-disabled=${String(this.#u)} aria-pressed=${e.pressed===null?m:String(e.pressed)} @click=${this.#y}>
  <span class="surface" part="surface"><span class="icon leading" aria-hidden="true" inert ?hidden=${!this.#c}><slot name="leading" @slotchange=${this.#b}></slot></span>
  <span class=${e.iconOnly?"label sr-only":"label"}>${e.label}</span>
  <span class="icon trailing" aria-hidden="true" inert ?hidden=${!this.#d}><slot name="trailing" @slotchange=${this.#b}></slot></span>
  ${e.loading?h`<span class="spinner" part="spinner" aria-hidden="true"><svg focusable="false" fill="none"><circle class="track"></circle><circle class="indicator"></circle></svg></span>`:m}</span>
 </button>${e.loading?h`<span class="sr-only" role="status">${e.loadingLabel}</span>`:m}`}};var ie=class{constructor(e,t){this.send=e,this.changed=t,this.active=!0,this.selection=null,this.generation=0,this.state={entries:[],selected:null,loading:!1,busy:!1,error:"",notice:""}}dispose(){this.active=!1,this.generation++,this.state.selected=null}async select(e){!this.active||this.state.busy||(this.selection=e||null,this.state.selected=null,this.state.error="",this.state.notice="",await this.refresh())}async refresh(){if(!this.active)return;let e=++this.generation,t=this.selection;this.state.loading=!0,this.changed();try{let i=await this.send({type:"my_verisure/management/catalog",...t?{config_entry_id:t}:{}});if(!this.active||e!==this.generation)return;if(!Array.isArray(i.entries)||(t?i.selected?.entry_id!==t:i.selected!==null))throw Error("catalog_scope");this.state.entries=i.entries,this.state.selected=i.selected}catch{this.active&&e===this.generation&&(this.state.selected=null,this.state.error="catalog_unavailable")}finally{this.active&&e===this.generation&&(this.state.loading=!1,this.changed())}}async execute(e,t,i){if(!this.active||this.state.busy||this.state.loading)return;let r=this.state.selected?.devices.find(s=>s.reference===e);if(!r||!r.actions.includes(t)||!Tt(t,i)){this.state.error="control_unavailable",this.changed();return}this.state.busy=!0,this.state.error="",this.state.notice="pending",this.changed();try{let s=await this.send({type:"call_service",domain:"my_verisure",service:t,service_data:{device_id:r.device_id,...i},return_response:!0});if(s?.response?.outcome!=="intervention_required"&&!Ct(t,i,s?.response))throw Error("unconfirmed_response");this.active&&(this.state.notice=s?.response?.outcome==="intervention_required"?"intervention_required":t==="get_sensor_modes"?"read_confirmed":"confirmed")}catch{this.active&&(this.state.error="unconfirmed",this.state.notice="")}finally{this.active&&(await this.refresh(),this.state.busy=!1,this.changed())}}};function Ct(a,e,t){if(!t||typeof t!="object"||Array.isArray(t))return!1;let i=Object.keys(t);return a==="rename_device"?i.length===1&&t.alias===e.alias:a==="set_device_chime"?i.length===1&&t.enabled===e.enabled:i.length!==3||!["partial_day","partial_night","total"].every(r=>Object.hasOwn(t,r))?!1:a==="get_sensor_modes"?t.total!==!1&&Object.values(t).every(r=>r===null||typeof r=="boolean"):t.total===!0&&Object.values(t).every(r=>typeof r=="boolean")&&Object.entries(e).every(([r,s])=>t[r]===s)}function Tt(a,e){if(!e||typeof e!="object"||Array.isArray(e))return!1;let t=Object.keys(e);switch(a){case"rename_device":return t.length===1&&t[0]==="alias"&&typeof e.alias=="string"&&/^[a-zA-Z0-9 ]{1,11}$/.test(e.alias)&&!!e.alias.trim();case"get_sensor_modes":return t.length===0;case"set_sensor_modes":return t.length>0&&t.every(i=>["partial_day","partial_night"].includes(i)&&typeof e[i]=="boolean");case"set_device_chime":return t.length===1&&t[0]==="enabled"&&typeof e.enabled=="boolean";default:return!1}}var re="config/config_entries/flow",lt={key_rename:["key_alias","key_confirm","key_ref"],key_rename_phone:["phone_id"],key_rename_verify:["otp_code"]},ct={management_disabled:"management_disabled",wifi_installation_unavailable:"protected_unavailable",key_rename_unavailable:"protected_unavailable",key_rename_expired:"protected_expired",key_rename_provider_blocked:"protected_paused"},xe=a=>typeof a=="string"&&/^[a-zA-Z0-9_-]{1,128}$/.test(a),ae=class{constructor(e,t,i=()=>performance.now()){this.request=e,this.changed=t,this.now=i,this.active=!0,this.generation=0,this.id=null,this.deadline=0,this.state=this._empty()}_empty(){return{entryId:null,step:null,options:[],busy:!1,error:"",notice:""}}_current(e){return this.active&&e===this.generation}async _delete(e){if(xe(e))try{await this.request("DELETE",re+"/"+e)}catch{}}async cancel(e=""){let t=this.id;this.generation++,this.id=null,this.state={...this._empty(),error:e},this.changed(),await this._delete(t)}async dispose(){this.active=!1,await this.cancel()}async tick(){return this.state.entryId&&this.now()>=this.deadline?(await this.cancel("protected_expired"),!0):!1}_adopt(e){if(!e||e.handler!=="my_verisure"||!xe(e.flow_id)||this.id!==null&&e.flow_id!==this.id)throw Error("flow_scope");this.id=e.flow_id}async start(e){if(!this.active||this.state.entryId||typeof e!="string"||!e||e.length>128)return;let t=++this.generation;this.deadline=this.now()+3e5,this.state={...this._empty(),entryId:e,busy:!0},this.changed();try{let i=await this.request("POST",re,{handler:"my_verisure",entry_id:e});if(!this._current(t)){await this._delete(i?.flow_id);return}if(xe(i?.flow_id)&&(this.id=i.flow_id),this._adopt(i),i.type==="menu"){if(i.step_id!=="installation_management"||!Array.isArray(i.menu_options)||!i.menu_options.includes("key_rename"))throw Error("flow_menu");if(i=await this.request("POST",re+"/"+this.id,{next_step_id:"key_rename"}),!this._current(t))return}this._receive(i,"open")}catch{this._current(t)&&await this.cancel("protected_unconfirmed")}finally{this._current(t)&&(this.state.busy=!1,this.changed())}}_receive(e,t){if(this._adopt(e),e.type==="abort"){let l=e.reason==="key_rename_successful"&&["key_rename","key_rename_verify"].includes(t);this.id=null,this.state={...this._empty(),notice:l?"protected_confirmed":"",error:l?"":Object.hasOwn(ct,e.reason)?ct[e.reason]:"protected_unconfirmed"};return}let i={open:["key_rename"],key_rename:["key_rename","key_rename_phone"],key_rename_phone:["key_rename_verify"],key_rename_verify:["key_rename_verify"]};if(e.type!=="form"||!i[t].includes(e.step_id)||!Array.isArray(e.data_schema))throw Error("flow_step");if(e.data_schema.map(l=>l.name).sort().join()!==lt[e.step_id].join())throw Error("flow_schema");let s=Object.keys(e.errors??{}).length>0;if(t===e.step_id&&!s)throw Error("flow_repeat");let n=[];if(e.step_id!=="key_rename_verify"){let l=e.step_id==="key_rename"?"key_ref":"phone_id";if(n=e.data_schema.find(c=>c.name===l).options,!Array.isArray(n)||!n.length||n.length>512)throw Error("flow_options");let o=new Set;n=n.map(c=>{if(!Array.isArray(c)||c.length!==2||!c.every(u=>typeof u=="string"&&u.length>0&&u.length<=256)||o.has(c[0]))throw Error("flow_options");if(l==="phone_id"&&!/^[•*xX…\s+-]+\d{1,4}$/.test(c[1]))throw Error("unmasked_phone");return o.add(c[0]),[c[0],c[1]]})}else if(e.data_schema[0].selector?.text?.type!=="password")throw Error("private_code_required");this.state.step=e.step_id,this.state.options=n,this.state.error=s?"protected_input_invalid":"",this.state.notice=e.step_id==="key_rename_verify"?"protected_sms_sent":""}_valid(e){if(!e||typeof e!="object"||Array.isArray(e)||Object.keys(e).sort().join()!==lt[this.state.step].join())return!1;if(this.state.step==="key_rename_verify")return typeof e.otp_code=="string"&&/^\d{6}$/.test(e.otp_code);let t=this.state.step==="key_rename"?e.key_ref:e.phone_id;return this.state.options.some(([i])=>i===t)?this.state.step!=="key_rename"||e.key_confirm===!0&&typeof e.key_alias=="string"&&e.key_alias.length<=25&&!!e.key_alias.trim():!1}async submit(e){if(!this.active||this.state.busy||!this.state.step)return;if(this.now()>=this.deadline){await this.tick();return}if(!this._valid(e)){this.state.error="protected_input_invalid",this.changed();return}let t=this.generation,i=this.state.step;this.state.busy=!0,this.state.error="",this.changed();try{let r=await this.request("POST",re+"/"+this.id,e);if(!this._current(t))return;this._receive(r,i)}catch{this._current(t)&&await this.cancel("protected_unconfirmed")}finally{this._current(t)&&(this.state.busy=!1,this.changed())}}};customElements.get("my-verisure-card-v1")||customElements.define("my-verisure-card-v1",class extends ee{});customElements.get("my-verisure-button-v1")||customElements.define("my-verisure-button-v1",class extends te{});var Ot={en:{installation:"Installation",choose:"Choose an installation",refresh:"Refresh view",devices:"Devices",empty:"No physical devices are available.",alias:"Name in Verisure",save:"Save name",read:"Read participation",day:"Day mode",night:"Night mode",chime:"Contact chime",on:"Enable",off:"Disable",yes:"Enabled",no:"Disabled",unknown:"Not observed",pending:"Waiting for Verisure confirmation",confirmed:"Saved and verified",read_confirmed:"Settings read and verified",intervention_required:"Verification required. Continue through Reconfigure.",unconfirmed:"The result could not be confirmed. Check the current setting before retrying.",catalog_unavailable:"The installation view is unavailable. Refresh to try again.",control_unavailable:"This control is unavailable.",management_disabled:"Installation management is disabled. Enable it in the integration options.",stale:"The installation snapshot is stale. Wait for the next update.",capabilities_unavailable:"Current permissions are unavailable.",inventory_unavailable:"The inventory could not be resolved safely.",restricted:"No supported changes are permitted for this device.",settings:"Integration and protected settings",note:"Device names change in Verisure. Local Home Assistant names and areas are preserved.",history:"Last confirmed",source:"Source",observed:"Observed",state:"State",device_program:"Device program",panel_confirmation:"Panel command confirmation",inventory:"Inventory",unknown_state:"Unknown",stale_state:"Expired",unconfirmed_state:"Unconfirmed",pending_state:"Pending",confirmed_state:"Confirmed",title:"Device settings",menu:"Open sidebar",error:"Action unavailable",keys:"Rename a key or remote",key:"Key or remote",key_alias:"New alias",key_confirm:"Save this alias in Verisure",key_continue:"Continue with this change",phone:"Verification phone",choose_private:"Choose an option",send_sms:"Send SMS",code:"Six-digit SMS code",verify:"Verify and save alias",cancel:"Close private form",protected_note:"Choose the key and confirm its new alias. This private form expires after five minutes. Closing it cannot undo a change already submitted.",protected_sms_sent:"Verisure confirmed sending the SMS. Enter the code to finish this alias change.",protected_confirmed:"Verisure confirmed the alias with a new read.",protected_input_invalid:"Check the selected option, required confirmation and field format.",protected_unconfirmed:"The operation could not be confirmed. Check the current alias before starting again. No automatic retry was made.",protected_unavailable:"Key management is unavailable for this installation.",protected_expired:"This private form expired. Start a new change after checking the current alias.",protected_paused:"Verisure paused requests. Wait before checking the alias or starting again."},es:{installation:"Instalaci\xF3n",choose:"Elige una instalaci\xF3n",refresh:"Actualizar vista",devices:"Dispositivos",empty:"No hay dispositivos f\xEDsicos disponibles.",alias:"Nombre en Verisure",save:"Guardar nombre",read:"Leer participaci\xF3n",day:"Modo d\xEDa",night:"Modo noche",chime:"Timbre del contacto",on:"Activar",off:"Desactivar",yes:"Activado",no:"Desactivado",unknown:"Sin consultar",pending:"Esperando la confirmaci\xF3n de Verisure",confirmed:"Guardado y verificado",read_confirmed:"Ajustes le\xEDdos y verificados",intervention_required:"Se requiere verificaci\xF3n. Contin\xFAa desde Reconfigurar.",unconfirmed:"No se pudo confirmar el resultado. Consulta el ajuste actual antes de reintentar.",catalog_unavailable:"La vista de la instalaci\xF3n no est\xE1 disponible. Actualiza para reintentar.",control_unavailable:"Este control no est\xE1 disponible.",management_disabled:"Gesti\xF3n de la instalaci\xF3n est\xE1 desactivada. Act\xEDvala en las opciones de la integraci\xF3n.",stale:"La informaci\xF3n de la instalaci\xF3n est\xE1 caducada. Espera la pr\xF3xima actualizaci\xF3n.",capabilities_unavailable:"Los permisos actuales no est\xE1n disponibles.",inventory_unavailable:"No se pudo identificar el inventario de forma segura.",restricted:"Este dispositivo no permite cambios compatibles.",settings:"Integraci\xF3n y ajustes protegidos",note:"El nombre cambia en Verisure. Se conservan los nombres y las \xE1reas locales de Home Assistant.",history:"\xDAltima confirmaci\xF3n",source:"Origen",observed:"Observaci\xF3n",state:"Estado",device_program:"Programa del dispositivo",panel_confirmation:"Confirmaci\xF3n del panel",inventory:"Inventario",unknown_state:"Desconocido",stale_state:"Caducado",unconfirmed_state:"Sin confirmar",pending_state:"Pendiente",confirmed_state:"Confirmado",title:"Ajustes de dispositivos",menu:"Abrir barra lateral",error:"Acci\xF3n no disponible",keys:"Renombrar una llave o mando",key:"Llave o mando",key_alias:"Nuevo alias",key_confirm:"Guardar este alias en Verisure",key_continue:"Continuar con este cambio",phone:"Tel\xE9fono de verificaci\xF3n",choose_private:"Elige una opci\xF3n",send_sms:"Enviar SMS",code:"C\xF3digo SMS de seis d\xEDgitos",verify:"Verificar y guardar alias",cancel:"Cerrar formulario privado",protected_note:"Elige la llave y confirma su nuevo alias. Este formulario privado caduca a los cinco minutos. Cerrarlo no deshace un cambio ya enviado.",protected_sms_sent:"Verisure ha confirmado el env\xEDo del SMS. Introduce el c\xF3digo para terminar este cambio de alias.",protected_confirmed:"Verisure ha confirmado el alias con una lectura nueva.",protected_input_invalid:"Revisa la opci\xF3n elegida, la confirmaci\xF3n y el formato de los campos.",protected_unconfirmed:"No se pudo confirmar la operaci\xF3n. Consulta el alias actual antes de empezar otra vez. No se ha reintentado autom\xE1ticamente.",protected_unavailable:"La gesti\xF3n de llaves no est\xE1 disponible en esta instalaci\xF3n.",protected_expired:"Este formulario privado ha caducado. Consulta el alias actual antes de iniciar otro cambio.",protected_paused:"Verisure ha pausado las peticiones. Espera antes de consultar el alias o empezar otra vez."}},Ae=class extends _{static properties={hass:{attribute:!1},narrow:{type:Boolean},panel:{attribute:!1},_revision:{state:!0}};static styles=w`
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
  `;constructor(){super(),this._revision=0,this._controller=null,this._protected=null,this._privateOpen=!1,this._expiryTimer=null,this._timer=null,clearInterval(this._expiryTimer),this._expiryTimer=null,this._protected?.dispose(),this._protected=null,this._privateOpen=!1,this._visibility=()=>{document.hidden||this._refresh()}}connectedCallback(){super.connectedCallback(),document.addEventListener("visibilitychange",this._visibility),this._connect()}disconnectedCallback(){super.disconnectedCallback(),document.removeEventListener("visibilitychange",this._visibility),clearInterval(this._timer),this._timer=null,this._controller?.dispose(),this._controller=null}updated(e){e.has("hass")&&this._connect()}_connect(){!this.isConnected||!this.hass||this._controller||(this._controller=new ie(e=>this.hass.callWS(e),()=>{this._revision++}),this._protected=new ae((...e)=>this.hass.callApi(...e),()=>{let e=this._privateOpen;this._privateOpen=!!this._protected?.state.entryId,this._revision++,e&&!this._privateOpen&&this._refresh()}),this._controller.refresh(),this._expiryTimer=setInterval(()=>this._protected.tick(),1e3),this._timer=setInterval(()=>{document.hidden||this._refresh()},15e3))}_refresh(){this.isConnected&&this._controller&&!this._protected?.state.entryId&&!this._controller.state.busy&&!this._controller.state.loading&&this._controller.refresh()}_t(e){return Ot[this.hass?.language?.startsWith("es")?"es":"en"][e]??e}_button(e,t,i=!1){return h`<my-verisure-button-v1
      .disabled=${i}
      .state=${P({label:e,variant:"outlined"})}
      @ha-press-request=${t}
    ></my-verisure-button-v1>`}_observation(e,t){let i=e.settings?.[t],r=i?.value,s=typeof r=="boolean"?this._t(r?"yes":"no"):typeof r=="string"?r:this._t("unknown");return h`<span>${s}</span>${i?h`<small
              >${this._t("state")}:
              ${this._t(i.state+"_state")}${i.source?h` · ${this._t("source")}: ${this._t(i.source)}`:""}${this._time(i.observed_at)}</small
            >${i.last_confirmed&&i.state!=="confirmed"?h`<small
                  >${this._t("history")}:
                  ${typeof i.last_confirmed.value=="boolean"?this._t(i.last_confirmed.value?"yes":"no"):i.last_confirmed.value??this._t("unknown")}${this._time(i.last_confirmed.observed_at)}</small
                >`:""}`:""}`}_time(e){return typeof e=="number"?h` · ${new Date(e*1e3).toLocaleString(this.hass?.language)}`:""}_setting(e,t,i,r,s,n){return h`<section class="setting" aria-label=${i}>
      <h3>${i}</h3>
      ${this._observation(e,t)}
      ${e.actions.includes(r)?h`<div class="actions">
            ${[!0,!1].map(l=>this._button(this._t(l?"on":"off")+" \xB7 "+i,()=>this._controller.execute(e.reference,r,{[s]:l}),n))}
          </div>`:""}
    </section>`}_device(e,t){return h`<my-verisure-card-v1
      .state=${H({title:e.alias||e.family,headingLevel:3})}
    >
      <p class="meta">${e.family}</p>
      ${e.actions.includes("rename_device")?h`<form
              @submit=${i=>{i.preventDefault();let r=i.currentTarget.elements.namedItem("alias");this._controller.execute(e.reference,"rename_device",{alias:r.value})}}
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
                .state=${P({label:this._t("save"),variant:"primary"})}
              ></my-verisure-button-v1>
            </form>
            ${e.settings?.alias?this._observation(e,"alias"):""}`:""}
      ${e.actions.includes("get_sensor_modes")?h`<div class="actions">
            ${this._button(this._t("read"),()=>this._controller.execute(e.reference,"get_sensor_modes",{}),t)}
          </div>`:""}
      ${e.actions.includes("get_sensor_modes")||e.actions.includes("set_sensor_modes")?h`${this._setting(e,"partial_day",this._t("day"),"set_sensor_modes","partial_day",t)}${this._setting(e,"partial_night",this._t("night"),"set_sensor_modes","partial_night",t)}`:""}
      ${e.actions.includes("set_device_chime")?this._setting(e,"chime",this._t("chime"),"set_device_chime","enabled",t):""}
      ${e.actions.length?"":h`<p>${this._t("restricted")}</p>`}
    </my-verisure-card-v1>`}_startKeyRename(){let e=this._controller.state;!e.busy&&!e.loading&&!e.selected?.reason&&e.selected?.actions.includes("rename_key")&&this._protected.start(e.selected.entry_id)}_privateSelect(e,t,i,r){return h`<label>${t}<select name=${e} required ?disabled=${r}>
      <option value="">${this._t("choose_private")}</option>
      ${i.map(([s,n])=>h`<option value=${s}>${n}</option>`)}
    </select></label>`}_privateForm(){let e=this._protected?.state;return e?h`
      ${e.error?h`<p class="status error" role="alert">${this._t(e.error)}</p>`:""}
      ${e.notice?h`<p class="status" role="status">${this._t(e.notice)}</p>`:""}
      ${e.entryId?h`<section class="private" aria-label=${this._t("keys")}>
        <h2>${this._t("keys")}</h2><p>${this._t("protected_note")}</p>
        ${e.step?h`<form autocomplete="off" @submit=${t=>{t.preventDefault();let i=t.currentTarget,r=Object.fromEntries(new FormData(i));e.step==="key_rename"&&(r.key_confirm=r.key_confirm==="on"),i.reset(),this._protected.submit(r)}}>
          ${e.step==="key_rename"?h`
            ${this._privateSelect("key_ref",this._t("key"),e.options,e.busy)}
            <label>${this._t("key_alias")}<input name="key_alias" maxlength="25" required ?disabled=${e.busy} /></label>
            <label><input name="key_confirm" type="checkbox" required ?disabled=${e.busy} />${this._t("key_confirm")}</label>
          `:e.step==="key_rename_phone"?this._privateSelect("phone_id",this._t("phone"),e.options,e.busy):h`
            <label>${this._t("code")}<input name="otp_code" type="password" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" minlength="6" maxlength="6" required ?disabled=${e.busy} /></label>
          `}
          <my-verisure-button-v1 type="submit" .disabled=${e.busy} .state=${P({label:this._t(e.step==="key_rename"?"key_continue":e.step==="key_rename_phone"?"send_sms":"verify"),variant:"primary"})}></my-verisure-button-v1>
        </form>`:h`<p role="status">${this._t("pending")}</p>`}
        ${this._button(this._t("cancel"),()=>this._protected.cancel(),e.busy)}
      </section>`:""}
    `:""}render(){let e=this._controller?.state??{entries:[],selected:null,loading:!0,busy:!1,error:"",notice:""},t=!!this._protected?.state.entryId,i=e.busy||e.loading||t;return h`<header>
        ${this.narrow?h`<button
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
              @change=${r=>this._controller.select(r.target.value)}
            >
              <option value="">${this._t("choose")}</option>
              ${e.entries.map(r=>h`<option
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
        ${e.selected?.actions.includes("rename_key")?h`<div class="actions">
          ${this._button(this._t("keys"),()=>this._startKeyRename(),i)}
        </div>`:""}
        ${this._privateForm()}
        ${e.error?h`<p class="status error" role="alert">
              ${this._t(e.error)}
            </p>`:""}
        ${e.notice?h`<p class="status" role="status">${this._t(e.notice)}</p>`:""}
        ${e.selected?.reason?h`<p class="status" role="status">
              ${this._t(e.selected.reason)}
            </p>`:""}
        ${e.selected?h`<h2>${this._t("devices")}</h2>
              ${e.selected.devices.length?"":h`<p>${this._t("empty")}</p>`}
              <div class="grid">
                ${Ye(e.selected.devices,r=>e.selected.entry_id+r.reference,r=>this._device(r,i))}
              </div>`:""}
      </main>`}};customElements.get("my-verisure-panel")||customElements.define("my-verisure-panel",Ae);
