<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { BriefcaseBusiness, FileText, History, LogOut, MessageSquareText } from 'lucide-vue-next'
import { api } from '../api/client'
import { authState, clearAuth } from '../auth'

const route = useRoute()
const router = useRouter()

async function logout(): Promise<void> {
  try {
    await api.logout()
  } finally {
    clearAuth()
    await router.replace('/login')
  }
}

const navItems = [
  { label: '简历管理', to: '/resumes', icon: FileText, prefix: '/resumes' },
  { label: '模拟面试', to: '/interviews/new', icon: MessageSquareText, prefix: '/interviews/new' },
  { label: '面试记录', to: '/interviews', icon: History, prefix: '/interviews' },
]

const activePath = computed(() => {
  if (route.path.startsWith('/resumes')) return '/resumes'
  if (route.path === '/interviews/new' || route.path.endsWith('/run')) return '/interviews/new'
  if (route.path === '/interviews' || /^\/interviews\/[^/]+$/.test(route.path)) return '/interviews'
  return '/interviews/new'
})
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar">
      <RouterLink to="/interviews/new" class="brand">
        <span class="brand-icon"><BriefcaseBusiness :size="22" /></span>
        <span>
          <strong>职途面试官</strong>
          <small>AI INTERVIEW</small>
        </span>
      </RouterLink>

      <nav class="side-nav" aria-label="主导航">
        <RouterLink
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          :class="['nav-item', { active: activePath === item.prefix }]"
        >
          <component :is="item.icon" :size="19" />
          <span>{{ item.label }}</span>
        </RouterLink>
      </nav>

      <div class="sidebar-foot">
        <RouterLink class="account-summary" to="/account" title="账号与数据">
          <strong>{{ authState.user?.display_name }}</strong>
          <small>{{ authState.user?.email }}</small>
        </RouterLink>
        <button type="button" title="退出登录" @click="logout"><LogOut :size="17" /></button>
      </div>
    </aside>

    <main class="main-content">
      <RouterView />
    </main>

    <nav class="mobile-nav" aria-label="移动端主导航">
      <RouterLink
        v-for="item in navItems"
        :key="item.to"
        :to="item.to"
        :class="{ active: activePath === item.prefix }"
      >
        <component :is="item.icon" :size="20" />
        <span>{{ item.label }}</span>
      </RouterLink>
    </nav>
  </div>
</template>
