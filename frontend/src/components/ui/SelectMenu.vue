<script setup lang="ts" generic="T extends string">
import {
  SelectContent,
  SelectItem,
  SelectItemIndicator,
  SelectItemText,
  SelectPortal,
  SelectRoot,
  SelectTrigger,
  SelectViewport,
} from 'reka-ui'
import { computed } from 'vue'

defineOptions({ inheritAttrs: false })

const props = withDefaults(
  defineProps<{
    options: readonly { value: T; label: string }[]
    id?: string
    label?: string
    size?: 'sm' | 'md'
    invalid?: boolean
    describedby?: string
  }>(),
  { id: undefined, label: undefined, size: 'md', invalid: false, describedby: undefined },
)
const model = defineModel<T>({ required: true })

// The library keeps '' for "nothing chosen", and our lists use it for "Any".
const EMPTY = '__empty__'
const inner = computed({
  get: () => model.value || EMPTY,
  set: (value: string) => (model.value = (value === EMPTY ? '' : value) as T),
})
const current = computed(() => props.options.find((o) => o.value === model.value)?.label ?? '')
</script>

<template>
  <SelectRoot v-model="inner">
    <SelectTrigger
      v-bind="$attrs"
      :id="id"
      :aria-label="label"
      :aria-invalid="invalid || undefined"
      :aria-describedby="describedby"
      :class="[
        'group inline-flex items-center justify-between gap-2 rounded-lg border bg-white text-left text-sm shadow-sm transition',
        'hover:border-slate-400 data-[state=open]:border-indigo-500 data-[state=open]:ring-2 data-[state=open]:ring-indigo-200',
        invalid ? 'border-red-400' : 'border-slate-300',
        size === 'sm' ? 'px-2.5 py-1' : 'px-3 py-2',
      ]"
    >
      <span class="truncate">{{ current }}</span>
      <svg
        aria-hidden="true"
        viewBox="0 0 20 20"
        class="size-4 shrink-0 text-slate-400 transition-transform duration-200 group-data-[state=open]:rotate-180"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        stroke-linecap="round"
        stroke-linejoin="round"
      >
        <path d="m5 7.5 5 5 5-5" />
      </svg>
    </SelectTrigger>
    <SelectPortal>
      <SelectContent
        position="popper"
        :side-offset="6"
        :body-lock="false"
        class="z-50 max-h-72 min-w-(--reka-select-trigger-width) overflow-hidden rounded-xl bg-white p-1 shadow-xl ring-1 ring-slate-200 data-[state=closed]:animate-pop-out data-[state=open]:animate-pop-in"
      >
        <SelectViewport class="max-h-70">
          <SelectItem
            v-for="option in options"
            :key="option.value"
            :value="option.value || EMPTY"
            class="relative flex cursor-pointer items-center rounded-lg py-2 pl-3 pr-9 text-sm outline-none select-none data-[highlighted]:bg-indigo-50 data-[state=checked]:font-medium data-[highlighted]:text-indigo-900"
          >
            <SelectItemText>{{ option.label }}</SelectItemText>
            <SelectItemIndicator class="absolute right-3 text-indigo-600">
              <svg
                aria-hidden="true"
                viewBox="0 0 20 20"
                class="size-4"
                fill="none"
                stroke="currentColor"
                stroke-width="2.5"
                stroke-linecap="round"
                stroke-linejoin="round"
              >
                <path d="m4.5 10.5 4 4 7-9" />
              </svg>
            </SelectItemIndicator>
          </SelectItem>
        </SelectViewport>
      </SelectContent>
    </SelectPortal>
  </SelectRoot>
</template>
