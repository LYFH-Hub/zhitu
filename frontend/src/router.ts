import { createRouter, createWebHistory } from 'vue-router'

import AppShell from './components/AppShell.vue'
import InterviewDetailView from './views/InterviewDetailView.vue'
import InterviewRunView from './views/InterviewRunView.vue'
import InterviewsView from './views/InterviewsView.vue'
import InterviewSetupView from './views/InterviewSetupView.vue'
import ResumeDetailView from './views/ResumeDetailView.vue'
import ResumesView from './views/ResumesView.vue'
import LoginView from './views/LoginView.vue'
import AccountView from './views/AccountView.vue'
import PrivacyView from './views/PrivacyView.vue'
import { accessToken } from './auth'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: LoginView, meta: { public: true } },
    { path: '/privacy', component: PrivacyView, meta: { public: true } },
    {
      path: '/',
      component: AppShell,
      children: [
        { path: '', redirect: '/interviews/new' },
        { path: 'interviews/new', component: InterviewSetupView },
        { path: 'interviews/:id/run', component: InterviewRunView },
        { path: 'interviews', component: InterviewsView },
        { path: 'interviews/:id', component: InterviewDetailView },
        { path: 'resumes', component: ResumesView },
        { path: 'resumes/:id', component: ResumeDetailView },
        { path: 'account', component: AccountView },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: '/interviews/new' },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach((to) => {
  const loggedIn = Boolean(accessToken())
  if (!to.meta.public && !loggedIn) return '/login'
  if (to.path === '/login' && loggedIn) return '/interviews/new'
  return true
})
