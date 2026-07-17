<script setup lang="ts">
import { ArrowLeft, BriefcaseBusiness, Database, LockKeyhole, ServerCog, Trash2 } from 'lucide-vue-next'
import { useRouter } from 'vue-router'

const router = useRouter()
</script>

<template>
  <main class="privacy-page">
    <header class="privacy-header">
      <button class="icon-button" type="button" title="返回" @click="router.back()"><ArrowLeft :size="20" /></button>
      <RouterLink class="brand" to="/"><span class="brand-icon"><BriefcaseBusiness :size="22" /></span><strong>职途面试官</strong></RouterLink>
    </header>
    <article>
      <span class="page-kicker">PRIVACY</span>
      <h1>隐私说明</h1>
      <p class="privacy-lead">本项目用于模拟面试练习。以下说明明确数据保存在哪里、如何处理，以及如何删除。</p>

      <section><Database :size="21" /><div><h2>保存哪些数据</h2><p>数据库会保存账号信息、简历解析文本与向量片段、面试问答、AI 报告，以及你主动提交的题目和整体反馈。原始 PDF 暂存于服务器上传目录。</p></div></section>
      <section><ServerCog :size="21" /><div><h2>大模型处理</h2><p>出题、追问、回答评价和报告生成时，相关简历片段与面试上下文会发送给配置的大模型 API 服务。请勿上传身份证号、银行卡号等与求职无关的敏感信息。</p></div></section>
      <section><LockKeyhole :size="21" /><div><h2>隔离与统计</h2><p>业务接口按登录用户 ID 隔离数据。监控和匿名使用报告只统计数量、耗时、评分与问题类型，不输出邮箱、简历正文、题目提示词或面试回答。</p></div></section>
      <section><Trash2 :size="21" /><div><h2>删除数据</h2><p>你可以删除单份简历或面试记录，也可以在“账号与数据”中永久注销。注销会级联删除关联数据库记录，并清理已保存的原始简历文件。</p></div></section>

      <p class="privacy-note">这是个人学习项目，不承诺生产级数据托管。在公开部署前，应启用 HTTPS、设置强密码和指标访问令牌，并按部署平台配置备份。</p>
    </article>
  </main>
</template>
