import{a_ as l,bF as c,aT as p,bQ as i,aS as s,aY as n,bA as t,by as o,aq as m,as as _,aX as v,aO as h,bl as g,aN as u}from"./index-CT0w-lfT.js";import{I as y}from"./IconFolderPlus-Cpht2guN.js";import{P as f}from"./PageHeader-S8yDKjJn.js";import{D as b}from"./DetailNav-DMq1-grK.js";import{D}from"./DetailHead-P8HwMv_7.js";import{C as d}from"./CodeBlock-EEWAbeFS.js";import"./SectionHeader-CSP-iA2M.js";import"./IconCopy-BFmeQ_qT.js";import"./IconSettings-QVD2oI0v.js";import"./useClipboard-CmObJHpv.js";import"./SwitchPanel-C2YUuZiw.js";import"./VSelectStepper-CDtQ0-t6.js";import"./IconDotsVertical-DSUusYrs.js";import"./CopyCodeButton-B5PllpWD.js";import"./IconCode-BYGpHaYn.js";const w={class:"ds-page"},S={class:"ds-section"},V={class:"mb-3"},C={class:"ds-note"},E={class:"ds-section"},N={class:"mb-3"},P={class:"ds-note"},k={class:"ds-frame ds-rail"},x={class:"ds-section"},A={class:"mb-3"},H={class:"ds-note"},T={class:"ds-frame"},I={class:"ds-shelf"},L={class:"ds-title"},R={class:"ds-section"},B={class:"mb-3"},q={class:"ds-card"},F={class:"ds-row"},M={class:"ds-part"},O={class:"ds-row"},$={class:"ds-part"},G={class:"ds-row"},Q={class:"ds-part"},X={class:"ds-row"},Y={class:"ds-part"},j={class:"ds-row"},z={class:"ds-part"},J={class:"ds-row"},K={class:"ds-part"},U={class:"ds-row"},W={class:"ds-part"},Z={class:"ds-row"},ss={class:"ds-part"},es={class:"ds-section"},ts={class:"mb-3"},r="RESEARCH@bc854947af58733bd93c3d",as=`// routes.ts — деталки дети общей рамки
{
  path: '/research',
  component: () => import('@/layout/templates/DetailShell.vue'),
  children: [
    { path: 'researches/:code', name: 'research-detail', component: … },
    { path: 'areas/:code',      name: 'research-area',   component: … },
  ],
}

// ResearchView.vue
useDetailRail(() => ({
  parent: PARENT_PATH,
  label: t('research.back.researches'),
  code: store.research?.code ?? '',
  appearance: true,
  sections: navSections.value,
  search: {
    label: t('research.research.detail.search'),
    value: store.search,
    update: (query) => { store.search = query },
    summary: store.searching ? t('research.research.detail.found', { n: store.matchCount }) : '',
  },
}))`,os=`<template>
  <div>
    <SectionError v-if="store.error" :error="store.error" />

    <!-- Имя артефакта принадлежит артефакту, поэтому стоит над содержимым, а не в колонке.
         Действия — у правого края этой же строки, на всех деталках в одном месте. -->
    <DetailHead :code="store.research.code" :loading="store.loading" @refresh="reload">
      <template #above><GroupLink v-bind="shelf" /></template>
      <TitleEditor variant="title" :heading="1" :title="store.research.title" … />
    </DetailHead>

    <VCard variant="outlined" rounded="lg">…</VCard>
  </div>
</template>`,ns="const parentPath = computed(() =>\n  source.value ? `/research/areas/${source.value.area_code}` : '/research/researches',\n)",is="/design-system/detail-nav",ds=l({__name:"DetailNavView",setup(rs){const{t:a}=c();return(ls,e)=>(g(),p(h,null,{default:i(()=>[s("div",w,[n(f,{title:t(a)("design-system.page.detail-nav.title"),description:t(a)("design-system.page.detail-nav.description"),"back-to":"/design-system"},null,8,["title","description"]),s("section",S,[s("h6",V,o(t(a)("design-system.section.detail-nav.rule")),1),s("p",C,o(t(a)("design-system.section.detail-nav.rule_note")),1)]),s("section",E,[s("h6",N,o(t(a)("design-system.section.detail-nav.panel")),1),s("p",P,o(t(a)("design-system.section.detail-nav.panel_note")),1),s("div",k,[n(b,{parent:is,label:t(a)("design-system.section.detail-nav.sample.exit"),code:r,appearance:""},null,8,["label"])]),n(d,{code:ns,lang:"ts"})]),s("section",x,[s("h6",A,o(t(a)("design-system.section.detail-nav.head")),1),s("p",H,o(t(a)("design-system.section.detail-nav.head_note")),1),s("div",T,[n(D,{code:r},{more:i(()=>[n(m,{"prepend-icon":t(y)},{default:i(()=>[n(_,null,{default:i(()=>[v(o(t(a)("design-system.section.detail-nav.sample.move_group")),1)]),_:1})]),_:1},8,["prepend-icon"])]),above:i(()=>[s("span",I,o(t(a)("design-system.section.detail-nav.sample.shelf")),1)]),default:i(()=>[s("h1",L,o(t(a)("design-system.section.detail-nav.sample.title")),1)]),_:1})])]),s("section",R,[s("h6",B,o(t(a)("design-system.section.detail-nav.parts")),1),s("div",q,[s("div",F,[e[0]||(e[0]=s("span",{class:"ds-tag"},"DetailLayout",-1)),s("p",M,o(t(a)("design-system.section.detail-nav.part.layout")),1),e[1]||(e[1]=s("span",{class:"ds-spec"},"320px + minmax(0, 1fr)",-1))]),s("div",O,[e[2]||(e[2]=s("span",{class:"ds-tag"},"назад",-1)),s("p",$,o(t(a)("design-system.section.detail-nav.part.back")),1),e[3]||(e[3]=s("span",{class:"ds-spec"},"история → parent",-1))]),s("div",G,[e[4]||(e[4]=s("span",{class:"ds-tag"},"оформление",-1)),s("p",Q,o(t(a)("design-system.section.detail-nav.part.appearance")),1),e[5]||(e[5]=s("span",{class:"ds-spec"},"карточка под панелью",-1))]),s("div",X,[e[6]||(e[6]=s("span",{class:"ds-tag"},"parent",-1)),s("p",Y,o(t(a)("design-system.section.detail-nav.part.parent")),1),e[7]||(e[7]=s("span",{class:"ds-spec"},"один уровень вверх",-1))]),s("div",j,[e[8]||(e[8]=s("span",{class:"ds-tag"},"code",-1)),s("p",z,o(t(a)("design-system.section.detail-nav.part.code")),1),e[9]||(e[9]=s("span",{class:"ds-spec"},"шапка + колонка",-1))]),s("div",J,[e[10]||(e[10]=s("span",{class:"ds-tag"},"DetailHead",-1)),s("p",K,o(t(a)("design-system.section.detail-nav.part.head")),1),e[11]||(e[11]=s("span",{class:"ds-spec"},"надпись над карточками",-1))]),s("div",U,[e[12]||(e[12]=s("span",{class:"ds-tag"},"обновить",-1)),s("p",W,o(t(a)("design-system.section.detail-nav.part.refresh")),1),e[13]||(e[13]=s("span",{class:"ds-spec"},"правый край первой строки",-1))]),s("div",Z,[e[14]||(e[14]=s("span",{class:"ds-tag"},"more",-1)),s("p",ss,o(t(a)("design-system.section.detail-nav.part.more")),1),e[15]||(e[15]=s("span",{class:"ds-spec"},"слот, иначе кнопки нет",-1))])])]),s("section",es,[s("h6",ts,o(t(a)("design-system.section.detail-nav.markup")),1),n(d,{code:as,lang:"ts"}),n(d,{code:os,lang:"vue"})])])]),_:1}))}}),Cs=u(ds,[["__scopeId","data-v-64427ecf"]]);export{Cs as default};
