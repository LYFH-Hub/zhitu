<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { AlertTriangle, ShieldCheck, Trash2, UserRound } from 'lucide-vue-next'
import { ElMessage, ElMessageBox } from 'element-plus'

import { api } from '../api/client'
import { authState, clearAuth } from '../auth'
import { formatDate, showError } from '../utils'

const router = useRouter()
const password = ref('')
const confirmation = ref('')
const deleting = ref(false)

async function deleteAccount(): Promise<void> {
  if (!password.value || confirmation.value !== 'DELETE') {
    ElMessage.warning('请输入当前密码，并输入 DELETE 确认')
    return
  }
  try {
    await ElMessageBox.confirm(
      '账号、简历、面试记录、报告和反馈将被永久删除，且无法恢复。',
      '确认永久注销账号',
      { confirmButtonText: '永久删除', cancelButtonText: '取消', type: 'warning' },
    )
  } catch {
    return
  }
  deleting.value = true
  try {
    await api.deleteAccount({ password: password.value, confirmation: confirmation.value })
    clearAuth()
    ElMessage.success('账号及关联数据已删除')
    await router.replace('/login')
  } catch (error) {
    ElMessage.error(showError(error))
  } finally {
    deleting.value = false
  }
}
</script>

<template>
  <div class="page account-page">
    <header class="page-header">
      <div>
        <span class="page-kicker">ACCOUNT & DATA</span>
        <h1>账号与数据</h1>
        <p>查看账号信息，并管理项目中保存的数据。</p>
      </div>
    </header>

    <section class="account-panel">
      <div class="account-panel-heading"><UserRound :size="20" /><h2>账号信息</h2></div>
      <dl>
        <div><dt>昵称</dt><dd>{{ authState.user?.display_name }}</dd></div>
        <div><dt>邮箱</dt><dd>{{ authState.user?.email }}</dd></div>
        <div><dt>创建时间</dt><dd>{{ authState.user ? formatDate(authState.user.created_at) : '-' }}</dd></div>
      </dl>
    </section>

    <section class="account-panel data-panel">
      <div class="account-panel-heading"><ShieldCheck :size="20" /><h2>保存的数据</h2></div>
      <p>项目会保存账号、上传的简历、向量片段、面试问答、报告与主动提交的反馈。不同账号的数据通过用户 ID 隔离。</p>
      <RouterLink to="/privacy">查看完整隐私说明</RouterLink>
    </section>

    <section class="account-panel danger-panel">
      <div class="account-panel-heading"><AlertTriangle :size="20" /><h2>注销账号</h2></div>
      <p>注销后将删除账号及其关联数据，同时清理服务器上保存的原始简历文件。此操作无法撤销。</p>
      <form class="delete-account-form" @submit.prevent="deleteAccount">
        <label><span>当前密码</span><input v-model="password" type="password" autocomplete="current-password" /></label>
        <label><span>输入 DELETE 确认</span><input v-model.trim="confirmation" autocomplete="off" /></label>
        <el-button native-type="submit" type="danger" :loading="deleting" :disabled="confirmation !== 'DELETE'">
          <Trash2 :size="17" />永久删除账号
        </el-button>
      </form>
    </section>
  </div>
</template>
