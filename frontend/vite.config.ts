import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  build: {
    chunkSizeWarningLimit: 1000,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('element-plus') || id.includes('@vueuse')) return 'element-plus'
          if (id.includes('lucide-vue-next')) return 'icons'
          if (id.includes('node_modules/vue') || id.includes('@vue/')) return 'vue-vendor'
        },
      },
    },
  },
  server: {
    port: 5173,
    strictPort: true,
  },
})
