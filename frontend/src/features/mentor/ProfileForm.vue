<script setup lang="ts">
import { useForm } from 'vee-validate'
import { computed, ref } from 'vue'

import type { MentorProfileWrite, OwnMentor } from '@/api/mentors'
import { fieldErrors, toProblem } from '@/api/problem'
import type { Skill } from '@/api/skills'
import PlaceSearch from '@/components/geo/PlaceSearch.vue'
import AlertMessage from '@/components/ui/AlertMessage.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import TextArea from '@/components/ui/TextArea.vue'
import TextField from '@/components/ui/TextField.vue'
import { zodSchema } from '@/lib/zodSchema'

import { MAX_SKILLS, profileSchema } from './profileForm'
import SkillPicker from './SkillPicker.vue'

const props = defineProps<{
  profile: OwnMentor | null
  skills: Skill[]
  save: (body: MentorProfileWrite) => Promise<unknown>
}>()
const emit = defineEmits<{ saved: [] }>()

const serverError = ref<string | null>(null)

// An archived skill is not in the catalog, but the profile may keep it.
const options = computed(() => {
  const own = (props.profile?.skills ?? []).filter((skill) => !skill.is_active)
  return [...props.skills, ...own]
})

const { handleSubmit, defineField, errors, isSubmitting, setErrors } = useForm({
  validationSchema: zodSchema(profileSchema),
  initialValues: {
    display_name: props.profile?.display_name ?? '',
    headline: props.profile?.headline ?? '',
    bio: props.profile?.bio ?? '',
    hourly_rate: props.profile?.hourly_rate ?? '',
    years_of_experience: props.profile ? String(props.profile.years_of_experience) : '',
    skill_ids: props.profile?.skills.map((skill) => skill.id) ?? [],
    location: props.profile?.location ?? null,
  },
})
const [displayName] = defineField('display_name')
const [headline] = defineField('headline')
const [bio] = defineField('bio')
const [hourlyRate] = defineField('hourly_rate')
const [years] = defineField('years_of_experience')
const [skillIds] = defineField('skill_ids')
const [location] = defineField('location')

const submit = handleSubmit(async (values) => {
  serverError.value = null
  try {
    await props.save({ ...values, years_of_experience: Number(values.years_of_experience) })
    emit('saved')
  } catch (error) {
    const problem = toProblem(error)
    if (problem.code === 'unknown_skills') setErrors({ skill_ids: problem.detail })
    else if (problem.errors.length) setErrors(fieldErrors(problem))
    else serverError.value = problem.detail
  }
})
</script>

<template>
  <form
    class="space-y-4 rounded-lg bg-white p-5 shadow-sm ring-1 ring-slate-200"
    novalidate
    @submit="submit"
  >
    <AlertMessage v-if="serverError">{{ serverError }}</AlertMessage>
    <TextField v-model="displayName" label="Name shown to mentees" :error="errors.display_name" />
    <TextField
      v-model="headline"
      label="Headline"
      hint="For example: Senior Python engineer"
      :error="errors.headline"
    />
    <TextArea v-model="bio" label="About you" :error="errors.bio" />
    <div class="grid gap-4 sm:grid-cols-2">
      <TextField
        v-model="hourlyRate"
        label="Hourly rate, USD"
        inputmode="decimal"
        :error="errors.hourly_rate"
      />
      <TextField
        v-model="years"
        label="Years of experience"
        inputmode="numeric"
        :error="errors.years_of_experience"
      />
    </div>
    <SkillPicker v-model="skillIds" :skills="options" :max="MAX_SKILLS" :error="errors.skill_ids" />
    <div class="space-y-2">
      <PlaceSearch
        label="Where you are (optional)"
        hint="Mentees see the city and a point rounded to about 1 km, never an address."
        @select="({ city, country, lat, lng }) => (location = { city, country, lat, lng })"
      />
      <p class="text-sm" data-testid="location">
        <template v-if="location">
          <strong>{{ [location.city, location.country].filter(Boolean).join(', ') }}</strong>
          <button
            type="button"
            class="ml-2 text-slate-600 hover:underline"
            @click="location = null"
          >
            Remove
          </button>
        </template>
        <template v-else>Online only: you won't appear on the map.</template>
      </p>
    </div>
    <BaseButton type="submit" :loading="isSubmitting">Save profile</BaseButton>
  </form>
</template>
