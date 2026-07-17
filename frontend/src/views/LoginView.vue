<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { BriefcaseBusiness, LogIn, UserPlus } from 'lucide-vue-next'
import { ElMessage } from 'element-plus'

import { api } from '../api/client'
import { setAuth } from '../auth'
import { showError } from '../utils'

const router = useRouter()
const mode = ref<'login' | 'register'>('login')
const email = ref('')
const displayName = ref('')
const password = ref('')
const loading = ref(false)
const title = computed(() => (mode.value === 'login' ? '登录账号' : '创建账号'))

async function submit(): Promise<void> {
  if (!email.value || !password.value || (mode.value === 'register' && !displayName.value)) {
    ElMessage.warning('请填写完整信息')
    return
  }
  loading.value = true
  try {
    const result = mode.value === 'login'
      ? await api.login({ email: email.value, password: password.value })
      : await api.register({
          email: email.value,
          display_name: displayName.value,
          password: password.value,
        })
    setAuth(result)
    await router.replace('/interviews/new')
  } catch (error) {
    ElMessage.error(showError(error))
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="auth-page">
    <section class="auth-brand">
      <span class="brand-icon"><BriefcaseBusiness :size="25" /></span>
      <p>职途面试官</p>
      <h1>把每次练习，变成可复盘的成长记录。</h1>
      <ul>
        <li>简历向量检索与个性化出题</li>
        <li>逐题追问、报告与薄弱点复训</li>
        <li>账号数据独立保存</li>
      </ul>
    </section>
    <section class="auth-form-wrap">
      <form class="auth-form" @submit.prevent="submit">
        <span class="page-kicker">ACCOUNT</span>
        <h2>{{ title }}</h2>
        <p>{{ mode === 'login' ? '继续你的模拟面试。' : '首个账号会接管本机已有项目数据。' }}</p>
        <label v-if="mode === 'register'">
          <span>昵称</span>
          <input v-model.trim="displayName" autocomplete="name" maxlength="50" placeholder="怎么称呼你" />
        </label>
        <label>
          <span>邮箱</span>
          <input v-model.trim="email" type="email" autocomplete="email" placeholder="name@example.com" />
        </label>
        <label>
          <span>密码</span>
          <input
            v-model="password"
            type="password"
            :autocomplete="mode === 'login' ? 'current-password' : 'new-password'"
            placeholder="至少 8 位"
          />
        </label>
        <el-button native-type="submit" type="primary" size="large" :loading="loading">
          <LogIn v-if="mode === 'login'" :size="18" />
          <UserPlus v-else :size="18" />
          {{ title }}
        </el-button>
        <button
          class="auth-switch"
          type="button"
          @click="mode = mode === 'login' ? 'register' : 'login'"
        >
          {{ mode === 'login' ? '没有账号？创建账号' : '已有账号？返回登录' }}
        </button>
        <RouterLink class="privacy-link" to="/privacy">隐私说明</RouterLink>
      </form>
    </section>
  </main>
</template>
