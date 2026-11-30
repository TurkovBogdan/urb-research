import{aZ as p,a_ as m,bF as d,aV as u,aT as f,bu as v,bA as e,h,aS as t,by as n,b2 as b,bs as S,aR as c,bl as i,a as g,aN as k}from"./index-CT0w-lfT.js";/**
 * @license @tabler/icons-vue v3.44.0 - MIT
 *
 * This source code is licensed under the MIT license.
 * See the LICENSE file in the root directory of this source tree.
 */var y=p("outline","search-off","SearchOff",[["path",{d:"M5.039 5.062a7 7 0 0 0 9.91 9.89m1.584 -2.434a7 7 0 0 0 -9.038 -9.057",key:"svg-0"}],["path",{d:"M3 3l18 18",key:"svg-1"}]]);const x={class:"section-error",role:"alert","aria-live":"polite"},B={class:"section-error__title"},E={class:"section-error__text"},I=m({__name:"SectionError",props:{error:{}},setup(o){const r=o,{t:s}=d(),a=c(()=>r.error instanceof g&&r.error.status===404),l=c(()=>a.value?s("common.errors.section.missing"):s("common.errors.section.failed"));return(_,A)=>(i(),u("div",x,[(i(),f(v(a.value?e(y):e(h)),{class:"section-error__icon",size:40,stroke:"1.5"})),t("p",B,n(l.value),1),t("p",E,n(e(b)(o.error)),1),S(_.$slots,"actions",{},void 0,!0)]))}}),T=k(I,[["__scopeId","data-v-10bc09e0"]]);export{T as S};
