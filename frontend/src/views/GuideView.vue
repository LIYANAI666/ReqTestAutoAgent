<script setup lang="ts">
/**
 * 使用指南（静态帮助内容，不涉及业务数据）
 */
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import AppCard from '@/components/ui/AppCard.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { t } from '@/i18n'

const router = useRouter()

interface GuideSection {
  id: string
  title: string
  points: string[]
}

const sections = computed<GuideSection[]>(() =>
  [1, 2, 3, 4, 5, 6, 7].map((index) => ({
    id: `guide-s${index}`,
    title: t(`guide.s${index}.title`),
    points: [
      t(`guide.s${index}.p1`),
      t(`guide.s${index}.p2`),
      t(`guide.s${index}.p3`)
    ]
  }))
)

const faqs = computed(() =>
  [1, 2, 3].map((index) => ({
    question: t(`guide.faq${index}.q`),
    answer: t(`guide.faq${index}.a`)
  }))
)

const nav = computed(() => [
  ...sections.value.map((section) => ({ id: section.id, title: section.title })),
  { id: 'guide-faq', title: t('guide.s8.title') }
])

function goTo(id: string) {
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}
</script>

<template>
  <div class="rt-page">
    <PageHeader :title="t('nav.guide')" :description="t('guide.desc')">
      <template #actions>
        <el-button @click="router.push('/projects/new')">{{ t('nav.projectCreate') }}</el-button>
        <el-button type="primary" @click="router.push('/analysis')">{{ t('nav.analysis') }}</el-button>
      </template>
    </PageHeader>

    <div class="guide-layout">
      <AppCard class="guide-toc" :title="t('guide.toc')" flush>
        <ul class="toc-list">
          <li v-for="item in nav" :key="item.id">
            <button type="button" class="toc-item" @click="goTo(item.id)">
              {{ item.title }}
            </button>
          </li>
        </ul>
      </AppCard>

      <div class="guide-content">
        <AppCard
          v-for="(section, index) in sections"
          :id="section.id"
          :key="section.id"
          class="guide-section"
        >
          <h2 class="guide-title">
            <span class="guide-index">{{ index + 1 }}</span>
            {{ section.title }}
          </h2>
          <ul class="guide-points">
            <li v-for="(point, pointIndex) in section.points" :key="pointIndex">{{ point }}</li>
          </ul>
        </AppCard>

        <AppCard id="guide-faq" class="guide-section">
          <h2 class="guide-title">
            <span class="guide-index">{{ 8 }}</span>
            {{ t('guide.s8.title') }}
          </h2>
          <div v-for="(item, index) in faqs" :key="index" class="faq-item">
            <p class="faq-question">{{ item.question }}</p>
            <p class="faq-answer">{{ item.answer }}</p>
          </div>
        </AppCard>
      </div>
    </div>
  </div>
</template>

<style scoped>
.guide-layout {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.guide-toc {
  position: sticky;
  top: 16px;
}

.toc-list {
  list-style: none;
  margin: 0;
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.toc-item {
  width: 100%;
  padding: 8px 10px;
  border: none;
  border-radius: var(--rt-radius-sm);
  background: transparent;
  font-family: inherit;
  font-size: 12.5px;
  color: var(--rt-text-2);
  text-align: left;
  cursor: pointer;
  transition: background 0.16s ease, color 0.16s ease;
}

.toc-item:hover {
  background: var(--rt-primary-soft);
  color: var(--rt-primary);
}

.guide-content {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.guide-section {
  scroll-margin-top: 16px;
}

.guide-title {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 0 0 12px;
  font-size: 15px;
  font-weight: 600;
  color: var(--rt-text);
}

.guide-index {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border-radius: var(--rt-radius-sm);
  background: var(--rt-primary-soft);
  color: var(--rt-primary);
  font-size: 12px;
  font-weight: 600;
}

.guide-points {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.85;
  color: var(--rt-text-2);
}

.faq-item {
  padding: 10px 0;
  border-bottom: 1px dashed var(--rt-border-soft);
}

.faq-item:last-child {
  border-bottom: none;
}

.faq-question {
  margin: 0 0 4px;
  font-size: 13px;
  font-weight: 600;
  color: var(--rt-text);
}

.faq-answer {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.75;
  color: var(--rt-text-2);
}

@media (max-width: 1100px) {
  .guide-layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .guide-toc {
    position: static;
  }
}
</style>
