import { createRouter, createWebHistory } from 'vue-router'

import { pageTitle } from '@/lib/usePageTitle'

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
      meta: { title: 'Find a mentor' },
    },
    {
      path: '/mentors/:id',
      name: 'mentor',
      component: () => import('@/features/mentor-page/MentorPageView.vue'),
      props: true,
      meta: { title: 'Mentor' },
    },
    {
      path: '/match',
      name: 'ai-match',
      component: () => import('@/features/ai/AiMatchView.vue'),
      meta: { title: 'AI match', requiresAuth: true },
    },
    {
      path: '/assistant/:id?',
      name: 'assistant',
      component: () => import('@/features/ai/AssistantView.vue'),
      props: true,
      meta: { title: 'Assistant', requiresAuth: true },
    },
    {
      path: '/plans',
      name: 'plans',
      component: () => import('@/features/ai/PlansView.vue'),
      meta: { title: 'Learning plan', requiresAuth: true },
    },
    {
      path: '/plans/:id',
      name: 'plan',
      component: () => import('@/features/ai/PlanView.vue'),
      props: true,
      meta: { title: 'Learning plan', requiresAuth: true },
    },
    {
      path: '/bookings',
      name: 'bookings',
      component: () => import('@/features/bookings/BookingsView.vue'),
      meta: { title: 'My bookings', requiresAuth: true, roles: ['mentee', 'mentor'] },
    },
    {
      path: '/messages/:id?',
      name: 'chats',
      component: () => import('@/features/chat/ChatsView.vue'),
      props: true,
      meta: { title: 'Messages', requiresAuth: true, roles: ['mentee', 'mentor'] },
    },
    {
      path: '/notifications',
      name: 'notifications',
      component: () => import('@/features/notifications/NotificationsView.vue'),
      meta: { title: 'Notifications', requiresAuth: true },
    },
    {
      path: '/get-matched',
      name: 'get-matched',
      component: () => import('@/features/leads/GetMatchedView.vue'),
      meta: { title: 'Get matched' },
    },
    {
      path: '/unsubscribe',
      name: 'unsubscribe',
      component: () => import('@/features/leads/UnsubscribeView.vue'),
      meta: { title: 'Unsubscribe' },
    },
    {
      path: '/admin/reviews',
      name: 'admin-reviews',
      component: () => import('@/features/admin/AdminReviewsView.vue'),
      meta: { title: 'Review comments', requiresAuth: true, roles: ['admin'] },
    },
    {
      path: '/admin/leads',
      name: 'admin-leads',
      component: () => import('@/features/admin/AdminLeadsView.vue'),
      meta: { title: 'Leads', requiresAuth: true, roles: ['admin'] },
    },
    {
      path: '/login',
      name: 'login',
      component: () => import('@/features/auth/LoginView.vue'),
      meta: { title: 'Log in', guestOnly: true },
    },
    {
      path: '/register',
      name: 'register',
      component: () => import('@/features/auth/RegisterView.vue'),
      meta: { title: 'Sign up', guestOnly: true },
    },
    {
      path: '/forgot-password',
      name: 'forgot-password',
      component: () => import('@/features/auth/ForgotPasswordView.vue'),
      meta: { title: 'Forgot password', guestOnly: true },
    },
    {
      path: '/reset-password',
      name: 'reset-password',
      component: () => import('@/features/auth/ResetPasswordView.vue'),
      meta: { title: 'New password' },
    },
    {
      path: '/verify-email',
      name: 'verify-email',
      component: () => import('@/features/auth/VerifyEmailView.vue'),
      meta: { title: 'Verify email' },
    },
    {
      path: '/account',
      name: 'account',
      component: () => import('@/features/account/AccountView.vue'),
      meta: { title: 'Your account', requiresAuth: true },
    },
    {
      path: '/mentor/profile',
      name: 'mentor-profile',
      component: () => import('@/features/mentor/MentorProfileView.vue'),
      meta: { title: 'Mentor profile', requiresAuth: true, roles: ['mentor'] },
    },
    {
      path: '/admin/users',
      name: 'admin-users',
      component: () => import('@/features/admin/AdminUsersView.vue'),
      meta: { title: 'Users', requiresAuth: true, roles: ['admin'] },
    },
    {
      path: '/admin/skills',
      name: 'admin-skills',
      component: () => import('@/features/admin/AdminSkillsView.vue'),
      meta: { title: 'Skills', requiresAuth: true, roles: ['admin'] },
    },
    {
      path: '/forbidden',
      name: 'forbidden',
      component: () => import('@/features/errors/ForbiddenView.vue'),
      meta: { title: 'No access' },
    },
    {
      path: '/status',
      name: 'status',
      component: () => import('@/features/status/StatusView.vue'),
      meta: { title: 'Status' },
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      component: () => import('@/features/errors/NotFoundView.vue'),
      meta: { title: 'Page not found' },
    },
  ],
})

// Tab title, history and bookmarks name the page. Views with a better name (a mentor's,
// a plan's goal) set document.title themselves through usePageTitle.
router.afterEach((to) => {
  document.title = pageTitle(to.meta.title)
})

export default router
