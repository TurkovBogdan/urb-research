<script setup lang="ts">
import { computed, onActivated, onBeforeUnmount, onDeactivated, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { IconDownload, IconFolderOpen, IconPackageExport, IconTrash } from '@tabler/icons-vue'

import PageLayout from '@/layout/templates/PageLayout.vue'
import PageHeader from '@/layout/components/PageHeader.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import { fmtDateTime } from '@/shared/utils/date'
import { humanSize } from '@/shared/utils/file-icon'
import {
  archiveDownloadUrl,
  migrationApi,
  type ArchiveRow,
  type BuildStatus,
  type MigrationOverview,
} from '../migrationApi'

const { t } = useI18n()

// Порция строк пишется за миллисекунды, сервер обновляет статус раз в полсекунды — секунды хватает.
const POLL_INTERVAL_MS = 1000
const countFormat = new Intl.NumberFormat('ru-RU')

// В архив уходят все девять таблиц, но человеку для ориентира хватает трёх.
const SHOWN_COUNTS: readonly { table: string; label: string }[] = [
  { table: 'research_group', label: 'about.migration.counts.groups' },
  { table: 'research_index', label: 'about.migration.counts.researches' },
  { table: 'web_search_page', label: 'about.migration.counts.pages' },
]

const overview = ref<MigrationOverview | null>(null)
const build = ref<BuildStatus | null>(null)
const loading = ref(true)
const starting = ref(false)
const opening = ref(false)
const folderUnopened = ref(false)
const pendingDelete = ref<ArchiveRow | null>(null)
const deleting = ref(false)
let pollTimer: ReturnType<typeof setTimeout> | null = null

const running = computed(() => build.value?.state === 'running')
const progress = computed(() => {
  const current = build.value
  if (!current || current.rows_total === 0) return 0
  return Math.round((current.rows_done / current.rows_total) * 100)
})
const counts = computed(() =>
  SHOWN_COUNTS.map(shown => ({
    ...shown,
    rows: overview.value?.tables.find(table => table.name === shown.table)?.rows,
  })),
)
const deleteOpen = computed({
  get: () => pendingDelete.value !== null,
  set: (open: boolean) => {
    if (!open) pendingDelete.value = null
  },
})

async function load() {
  try {
    const current = await migrationApi.overview()
    overview.value = current
    build.value = current.build
  } finally {
    loading.value = false
  }
  if (running.value) schedulePoll()
}

function schedulePoll() {
  stopPolling()
  pollTimer = setTimeout(poll, POLL_INTERVAL_MS)
}

function stopPolling() {
  if (pollTimer === null) return
  clearTimeout(pollTimer)
  pollTimer = null
}

async function poll() {
  pollTimer = null
  try {
    build.value = await migrationApi.status()
  } catch {
    // Отказ уже показан сообщением клиента; следующий опрос попробует снова.
  }
  if (running.value) {
    schedulePoll()
    return
  }
  // Сборка закончилась — новый архив появится в списке.
  await load()
}

async function startBuild() {
  starting.value = true
  try {
    build.value = await migrationApi.build()
    schedulePoll()
  } finally {
    starting.value = false
  }
}

async function openFolder() {
  opening.value = true
  folderUnopened.value = false
  try {
    await migrationApi.openFolder()
  } catch {
    folderUnopened.value = true
  } finally {
    opening.value = false
  }
}

async function deleteArchive() {
  const archive = pendingDelete.value
  if (!archive) return
  deleting.value = true
  try {
    await migrationApi.remove(archive.name)
    pendingDelete.value = null
    await load()
  } finally {
    deleting.value = false
  }
}

function formatCount(value: number | undefined): string {
  return value === undefined ? '—' : countFormat.format(value)
}

onActivated(load)
onDeactivated(stopPolling)
onBeforeUnmount(stopPolling)
</script>

<template>
  <PageLayout>
    <PageHeader :title="t('about.migration.page.title')" :description="t('about.migration.page.description')">
      <template #actions>
        <VBtn variant="outlined" :prepend-icon="IconFolderOpen" :loading="opening" @click="openFolder">
          {{ t('about.migration.actions.open_folder') }}
        </VBtn>
        <VBtn
          color="primary"
          variant="flat"
          :prepend-icon="IconPackageExport"
          :loading="starting || running"
          :disabled="loading"
          @click="startBuild"
        >
          {{ t('about.migration.actions.build') }}
        </VBtn>
      </template>
    </PageHeader>

    <p v-if="folderUnopened" class="migration__warn migration__note">{{ t('about.migration.folder.unopened') }}</p>

    <VCard variant="outlined" rounded="lg" class="migration__summary">
      <VCardText>
        <div class="counts">
          <div v-for="count in counts" :key="count.table" class="counts__item">
            <div class="counts__label">{{ t(count.label) }}</div>
            <div class="counts__value">{{ formatCount(count.rows) }}</div>
          </div>
        </div>

        <div v-if="build?.state === 'running'" class="migration__progress">
          <VProgressLinear
            :model-value="progress"
            :indeterminate="build.rows_total === 0"
            color="primary"
            height="6"
            rounded
          />
          <span v-if="build.rows_total > 0" class="migration__percent">{{ progress }}%</span>
        </div>
        <p v-else-if="build?.state === 'failed'" class="migration__warn migration__state">
          {{ t('about.migration.build.failed', { error: build.error ?? '' }) }}
        </p>
        <p v-else-if="build?.state === 'interrupted'" class="migration__warn migration__state">
          {{ t('about.migration.build.interrupted') }}
        </p>
      </VCardText>
    </VCard>

    <VCard variant="outlined" rounded="lg">
      <VCardTitle class="migration__title">{{ t('about.migration.archives.title') }}</VCardTitle>
      <VList v-if="overview?.archives.length" density="compact" class="migration__list">
        <VListItem
          v-for="archive in overview.archives"
          :key="archive.name"
          :title="archive.name"
          :subtitle="`${humanSize(archive.bytes)} · ${fmtDateTime(archive.created_at)}`"
        >
          <template #append>
            <VBtn
              :href="archiveDownloadUrl(archive.name)"
              download
              variant="text"
              :icon="IconDownload"
              :aria-label="t('about.migration.archives.download')"
            />
            <VBtn
              variant="text"
              color="error"
              :icon="IconTrash"
              :aria-label="t('about.migration.archives.delete')"
              @click="pendingDelete = archive"
            />
          </template>
        </VListItem>
      </VList>
      <VCardText v-else class="migration__muted">{{ t('about.migration.archives.empty') }}</VCardText>
    </VCard>

    <ConfirmDialog
      v-model="deleteOpen"
      :title="t('about.migration.archives.delete_title')"
      :text="t('about.migration.archives.delete_text', { name: pendingDelete?.name ?? '' })"
      :confirm-label="t('about.migration.archives.delete_ok')"
      :loading="deleting"
      @confirm="deleteArchive"
    />
  </PageLayout>
</template>

<style scoped>
.migration__summary {
  margin-bottom: 16px;
}

.counts {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.counts__label {
  color: var(--text-muted);
  font-size: 13px;
}

.counts__value {
  font-size: 24px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.migration__progress {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 16px;
}

.migration__percent {
  color: var(--text-muted);
  font-variant-numeric: tabular-nums;
  min-width: 40px;
  text-align: right;
}

.migration__state {
  margin: 16px 0 0;
}

.migration__title {
  font-size: 15px;
}

.migration__list :deep(.v-list-item-title) {
  font-family: var(--font-mono, monospace);
  font-size: 13px;
}

.migration__muted {
  color: var(--text-muted);
}

.migration__warn {
  color: var(--warn);
}

.migration__note {
  margin: 0 0 12px;
}
</style>
