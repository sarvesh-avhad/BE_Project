import {defineConfig} from '@playwright/test'
import path from 'node:path'

export default defineConfig({testDir:'e2e',workers:1,timeout:150000,expect:{timeout:15000},
  use:{baseURL:process.env.CLASSMIND_TEST_URL||'http://127.0.0.1:8000',channel:process.env.CHROME_CHANNEL||'chrome',
    permissions:['microphone'],launchOptions:{args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',
      '--use-file-for-fake-audio-capture='+path.resolve('../.local/test-speech.wav')]}}
})
