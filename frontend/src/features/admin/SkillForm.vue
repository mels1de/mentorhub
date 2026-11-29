<script setup lang="ts">
import { useForm } from 'vee-validate'
import { ref } from 'vue'

import { fieldErrors, toProblem } from '@/api/problem'
import type { Skill } from '@/api/skills'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import SelectField from '@/components/ui/SelectField.vue'
import TextField from '@/components/ui/TextField.vue'
import { zodSchema } from '@/lib/zodSchema'

import { CATEGORY_OPTIONS, skillSchema } from './skillForm'
import { useSkillMutations } from './useSkills'

const props = defineProps<{ skill?: Skill }>()
const emit = defineEmits<{ saved: []; cancel: [] }>()

const { create, update } = useSkillMutations()
const serverError = ref<string | null>(null)

const { handleSubmit, defineField, errors, isSubmitting, setErrors } = useForm({
  validationSchema: zodSchema(skillSchema),
  initialValues: {
    name: props.skill?.name ?? '',
    category: props.skill?.category ?? ('language' as const),
  },
})
const [name] = defineField('name')
const [category] = defineField('category')

const submit = handleSubmit(async (values) => {
  serverError.value = null
  try {
    if (props.skill) await update.mutateAsync({ id: props.skill.id, body: values })
    else await create.mutateAsync(values)
    emit('saved')
  } catch (error) {
    const problem = toProblem(error)
    if (problem.code === 'skill_exists') setErrors({ name: problem.detail })
    else if (problem.errors.length) setErrors(fieldErrors(problem))
    else serverError.value = problem.detail
  }
})
</script>

<template>
  <form
    class="space-y-4 rounded-lg bg-white p-4 shadow-sm ring-1 ring-slate-200"
    novalidate
    @submit="submit"
  >
    <h2 class="font-medium">{{ skill ? `Edit ${skill.name}` : 'New skill' }}</h2>
    <AlertMessage v-if="serverError">{{ serverError }}</AlertMessage>
    <div class="grid gap-4 sm:grid-cols-2">
      <TextField v-model="name" label="Name" :error="errors.name" />
      <SelectField
        v-model="category"
        label="Category"
        :options="CATEGORY_OPTIONS"
        :error="errors.category"
      />
    </div>
    <div class="flex gap-2">
      <BaseButton type="submit" :loading="isSubmitting">Save</BaseButton>
      <BaseButton variant="secondary" @click="emit('cancel')">Cancel</BaseButton>
    </div>
  </form>
</template>
