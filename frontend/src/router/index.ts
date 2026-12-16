import { createRouter, createWebHistory } from 'vue-router'

export const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'home',
      component: () => import('@/features/home/HomeView.vue'),
    },
    {
      path: '/mentors',
      name: 'catalog',
      component: () => import('@/features/catalog/CatalogView.vue'),
    },
    {
      path: '/mentors/:id',
      name: 'mentor',
      component: () => import('@/features/mentor-page/MentorPageView.vue'),
      props: true,
    },
    {
      path: '/match',
      name: 'ai-match',
      component: () => import('@/features/ai/AiMatchView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/assistant/:id?',
      name: 'assistant',
      component: () => import('@/features/ai/AssistantView.vue'),
      props: true,
      meta: { requiresAuth: true },
    },
    {
      path: '/plans',
      name: 'plans',
      component: () => import('@/features/ai/PlansView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/plans/:id',
      name: 'plan',
      component: () => import('@/features/ai/PlanView.vue'),
      props: true,
      meta: { requiresAuth: true },
    },
    {
      path: '/bookings',
      name: 'bookings',
      component: () => import('@/features/bookings/BookingsView.vue'),
      meta: { requiresAuth: true, roles: ['mentee', 'mentor'] },
    },
    {
      path: '/messages/:id?',
      name: 'chats',
      component: () => import('@/features/chat/ChatsView.vue'),
      props: true,
      meta: { requiresAuth: true, roles: ['mentee', 'mentor'] },
    },
    {
      path: '/notifications',
      name: 'notifications',
      component: () => import('@/features/notifications/NotificationsView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/get-matched',
      name: 'get-matched',
      component: () => import('@/features/leads/GetMatchedView.vue'),
    },
    {
      path: '/unsubscribe',
      name: 'unsubscribe',
      component: () => import('@/features/leads/UnsubscribeView.vue'),
    },
    {
      path: '/admin/reviews',
      name: 'admin-reviews',
      component: () => import('@/features/admin/AdminReviewsView.vue'),
      meta: { requiresAuth: true, roles: ['admin'] },
    },
    {
      path: '/admin/leads',
      name: 'admin-leads',
      component: () => import('@/features/admin/AdminLeadsView.vue'),
      meta: { requiresAuth: true, roles: ['admin'] },
    },
    {
      path: '/login',
      name: 'login',
      component: () => import('@/features/auth/LoginView.vue'),
      meta: { guestOnly: true },
    },
    {
      path: '/register',
      name: 'register',
      component: () => import('@/features/auth/RegisterView.vue'),
      meta: { guestOnly: true },
    },
    {
      path: '/forgot-password',
      name: 'forgot-password',
      component: () => import('@/features/auth/ForgotPasswordView.vue'),
      meta: { guestOnly: true },
    },
    {
      path: '/reset-password',
      name: 'reset-password',
      component: () => import('@/features/auth/ResetPasswordView.vue'),
    },
    {
      path: '/verify-email',
      name: 'verify-email',
      component: () => import('@/features/auth/VerifyEmailView.vue'),
    },
    {
      path: '/account',
      name: 'account',
      component: () => import('@/features/account/AccountView.vue'),
      meta: { requiresAuth: true },
    },
    {
      path: '/mentor/profile',
      name: 'mentor-profile',
      component: () => import('@/features/mentor/MentorProfileView.vue'),
      meta: { requiresAuth: true, roles: ['mentor'] },
    },
    {
      path: '/admin/users',
      name: 'admin-users',
      component: () => import('@/features/admin/AdminUsersView.vue'),
      meta: { requiresAuth: true, roles: ['admin'] },
    },
    {
      path: '/admin/skills',
      name: 'admin-skills',
      component: () => import('@/features/admin/AdminSkillsView.vue'),
      meta: { requiresAuth: true, roles: ['admin'] },
    },
    {
      path: '/forbidden',
      name: 'forbidden',
      component: () => import('@/features/errors/ForbiddenView.vue'),
    },
    {
      path: '/status',
      name: 'status',
      component: () => import('@/features/status/StatusView.vue'),
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      component: () => import('@/features/errors/NotFoundView.vue'),
    },
  ],
})

export default router
