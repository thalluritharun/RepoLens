import {defineConfig} from '@playwright/test';
export default defineConfig({testDir:'./tests',timeout:30000,use:{baseURL:process.env.TEST_BASE_URL||'http://localhost:3000',headless:true,trace:'retain-on-failure'},workers:1,reporter:'list'});
