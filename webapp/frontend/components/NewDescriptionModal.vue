<script setup lang="ts">
import { $authFetch } from "~/auth_fetch";
import { descriptionEntityTypes, descriptionEntityType } from "~/utils/descriptions";

const props = defineProps<{
  isOpen: boolean;
  allLabels: any;
}>();

const emit = defineEmits<{
  (e: "update:isOpen", value: boolean): void;
  (e: "queued"): void;
  (e: "error", error: any): void;
}>();

const config = useRuntimeConfig();
const baseUrl = config.public.baseUrl;

const entityType = ref("person");
const entity = ref<any | null>(null);
const preview = ref<any | null>(null);
// The prompt in the editors, sent with the request only if it differs from the preview.
const systemInstruction = ref("");
const promptText = ref("");
const loadingPreview = ref(false);
const submitting = ref(false);

const entities = computed(() => {
  const key = descriptionEntityType(entityType.value)!.labelsKey;
  const list: any[] = props.allLabels?.[key] ?? [];
  return [...list].sort((a, b) => articleCount(b) - articleCount(a));
});

const promptEdited = computed(
  () =>
    !!preview.value &&
    (systemInstruction.value !== preview.value.system_instruction || promptText.value !== preview.value.prompt)
);
const promptValid = computed(() => !promptEdited.value || (!!systemInstruction.value.trim() && !!promptText.value.trim()));

watch(entityType, () => {
  entity.value = null;
});
watch(entity, () => {
  preview.value = null;
});

function articleCount(e: any): number {
  return e.count ?? e.article_count ?? 0;
}

// There are tens of thousands of persons, so only the most used matches are listed.
function searchEntities(q: string) {
  const query = q.trim().toLocaleLowerCase("hu");
  return entities.value
    .filter((e) => e.name?.toLocaleLowerCase("hu").includes(query))
    .slice(0, 50);
}

function close() {
  emit("update:isOpen", false);
}

async function loadPreview() {
  loadingPreview.value = true;
  try {
    preview.value = await $authFetch(baseUrl + "/api/descriptions/prompt", {
      query: { entity_type: entityType.value, entity_id: entity.value.id },
    });
    resetPrompt();
  } catch (error) {
    emit("error", error);
  } finally {
    loadingPreview.value = false;
  }
}

function resetPrompt() {
  systemInstruction.value = preview.value?.system_instruction ?? "";
  promptText.value = preview.value?.prompt ?? "";
}

async function submit() {
  submitting.value = true;
  try {
    await $authFetch(baseUrl + "/api/descriptions", {
      method: "POST",
      body: {
        entity_type: entityType.value,
        entity_id: entity.value.id,
        ...(promptEdited.value ? { system_instruction: systemInstruction.value, prompt: promptText.value } : {}),
      },
    });
    entity.value = null;
    emit("queued");
    close();
  } catch (error) {
    emit("error", error);
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <UModal :model-value="isOpen" @update:model-value="emit('update:isOpen', $event)" :ui="{ width: 'sm:max-w-3xl' }">
    <div class="p-6">
      <div class="flex justify-between items-center mb-4">
        <h2 class="text-xl font-bold">Új leírás generálása</h2>
        <UButton icon="i-heroicons-x-mark" color="gray" variant="ghost" @click="close" />
      </div>

      <div class="flex gap-2 flex-wrap">
        <USelect v-model="entityType" :options="descriptionEntityTypes" option-attribute="label"
          value-attribute="value" class="w-40" />
        <!-- Recreated on type change, the search results do not follow the entity list otherwise. -->
        <USelectMenu :key="entityType" v-model="entity" :searchable="searchEntities"
          searchable-placeholder="Keresés..." option-attribute="name" class="flex-grow min-w-64"
          :loading="!allLabels">
          <template #label>
            <span v-if="entity" class="truncate">{{ entity.name }}</span>
            <span v-else class="text-gray-500">Válassz ki egyet...</span>
          </template>
          <template #option="{ option }">
            <span class="truncate">{{ option.name }}</span>
            <span class="text-xs text-gray-500 flex-shrink-0">{{ articleCount(option).toLocaleString('hu-HU') }} cikk</span>
          </template>
        </USelectMenu>
      </div>

      <p class="text-sm text-gray-500 mt-3">
        A generálás a háttérben fut, a kész javaslat az Ellenőrizendő fülön jelenik meg. A prompt előnézet nem
        küld kérést a modellnek, de a promptot átírhatod, és a generálás az átírt prompttal indul.
      </p>

      <div v-if="preview" class="mt-4">
        <p class="text-sm text-gray-600 mb-1">
          {{ preview.article_count }} KMDB cikk a promptban,
          {{ preview.web_search ? "a további forrásokat a modell webes kereséssel keresi meg." : "a modell nem keres a weben, csak ezekből dolgozik." }}
        </p>
        <p class="text-sm font-semibold mt-3 mb-1">Rendszerprompt</p>
        <UTextarea v-model="systemInstruction" autoresize :rows="4" :maxrows="12" resize
          size="xs" textarea-class="font-mono" />
        <p class="text-sm font-semibold mt-3 mb-1">Prompt</p>
        <UTextarea v-model="promptText" autoresize :rows="8" :maxrows="24" resize
          size="xs" textarea-class="font-mono" />
        <div v-if="promptEdited" class="flex items-center gap-2 mt-1">
          <p class="text-xs" :class="promptValid ? 'text-amber-700' : 'text-red-700'">
            {{ promptValid ? "Átírt prompt: újragenerálásnál is ez lesz elküldve." : "A rendszerprompt és a prompt sem lehet üres." }}
          </p>
          <UButton size="xs" color="gray" variant="ghost" icon="i-heroicons-arrow-uturn-left" @click="resetPrompt">
            Visszaállítás
          </UButton>
        </div>
      </div>

      <div class="flex justify-end gap-2 mt-4">
        <UButton color="gray" variant="outline" :disabled="!entity" :loading="loadingPreview" @click="loadPreview">
          {{ preview ? "Prompt újratöltése" : "Prompt előnézet" }}
        </UButton>
        <UButton :disabled="!entity || !promptValid" :loading="submitting" @click="submit">
          {{ promptEdited ? "Generálás az átírt prompttal" : "Generálás indítása" }}
        </UButton>
      </div>
    </div>
  </UModal>
</template>
