<script setup lang="ts">import { ref, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import { useUserStore } from '@/stores/user';
import { icons } from '@/icons';
import { ElMessage } from 'element-plus';
import { getCaptcha, verifyCaptcha } from '@/utils/captcha';
import type { LoginType } from '@/stores/user';
import { useI18n } from '@/i18n';
const { t } = useI18n();
const router = useRouter();
const userStore = useUserStore();
// 当前视图模式：login 或 register
const currentView = ref<'login' | 'register'>('login');
// 注册模式：phone（手机号+短信验证码）或 email（邮箱+密码，无需短信）
const registerMode = ref<'phone' | 'email'>('phone');
// 登录方式
const loginType = ref<LoginType>('username');
// 记住我
const rememberMe = ref(false);
// 登录表单数据
const loginForm = ref({
 username: '',
 password: '',
 captcha: '',
 smsCode: ''
});
// 注册表单数据
const registerForm = ref({
 phone: '',
 imageCaptcha: '',
 smsCode: '',
 account: '',
 accountType: 'username' as 'username' | 'email',
 password: '',
 confirmPassword: '',
 nickname: '',
 agreeTerms: false,
 // 邮箱注册专用字段
 emailRegisterEmail: '',
 emailRegisterUsername: '',
 emailRegisterNickname: ''
});
// 错误状态
const loginErrors = ref({
 username: '',
 password: '',
 captcha: '',
 smsCode: ''
});
const registerErrors = ref({
 phone: '',
 imageCaptcha: '',
 smsCode: '',
 account: '',
 password: '',
 confirmPassword: '',
 nickname: '',
 agreeTerms: ''
});
// 状态
const loading = ref(false);
const guestLoading = ref(false);

/** 跳过登录：以访客身份进入（后端签发真实 token，可正常浏览与生成）。 */
async function handleGuestLogin() {
  if (guestLoading.value) return;
  guestLoading.value = true;
  try {
    const result = await userStore.loginAsGuest();
    if (result.success) {
      ElMessage.success(t('login.guestEntered'));
      router.push('/dashboard');
    }
    else {
      ElMessage.error(result.message || t('login.guestFailed'));
    }
  }
  finally {
    guestLoading.value = false;
  }
}
const loginCaptchaImage = ref('');
const registerCaptchaImage = ref('');
const captchaKey = ref('');
const loginSmsCountdown = ref(0);
const registerSmsCountdown = ref(0);
// 弹窗状态
const showAgreeModal = ref(false);
const showTermsModal = ref(false);
const showPrivacyModal = ref(false);
const activeModalTab = ref<'terms' | 'privacy'>('terms');
// 密码可见性
const showLoginPwd = ref(false);
const showRegisterPwd = ref(false);
const showRegisterConfirmPwd = ref(false);
// 密码强度
const registerPwdStrength = ref(0);
// 登录方式选项
const loginOptions = [
 { value: 'username', labelKey: 'login.accountLogin' },
 { value: 'phone', labelKey: 'login.phoneLogin' }
];
// 刷新登录图片验证码
function refreshLoginCaptcha() {
 const result = getCaptcha();
 loginCaptchaImage.value = result.image;
 loginForm.value.captcha = '';
 loginErrors.value.captcha = '';
}
// 刷新注册图片验证码
async function refreshRegisterCaptcha() {
 try {
 const response = await fetch('/api/v1/auth/captcha/image?' + Date.now());
 const blob = await response.blob();
 registerCaptchaImage.value = URL.createObjectURL(blob);
 captchaKey.value = response.headers.get('X-Captcha-Key') || '';
 registerForm.value.imageCaptcha = '';
 registerErrors.value.imageCaptcha = '';
 }
 catch (error) {
 console.error('获取验证码失败:', error);
 registerCaptchaImage.value = '';
 captchaKey.value = '';
 }
}
// 切换视图
function switchView(view: 'login' | 'register') {
 console.log('switchView called with:', view);
 currentView.value = view;
 console.log('currentView updated to:', currentView.value);
 if (view === 'login') {
 refreshLoginCaptcha();
 }
 else {
 refreshRegisterCaptcha();
 }
}
// 切换登录方式
function switchLoginType(type: LoginType) {
 loginType.value = type;
 loginForm.value = {
 username: '',
 password: '',
 captcha: '',
 smsCode: ''
 };
 loginErrors.value = {
 username: '',
 password: '',
 captcha: '',
 smsCode: ''
 };
 loginSmsCountdown.value = 0;
 refreshLoginCaptcha();
}
// 切换注册模式
function switchRegisterMode(mode: 'phone' | 'email') {
  registerMode.value = mode;
}
// ========== 登录验证函数 ==========
function validateLoginUsername(): string {
 const value = loginForm.value.username.trim();
 if (!value)
 return t('login.usernameRequired');
 if (value.length < 4)
 return t('login.usernameTooShort');
 if (value.length > 32)
 return t('login.usernameTooLong');
 if (!/^[a-zA-Z0-9_-]+$/.test(value))
 return t('login.usernameCharset');
 if (/^\d+$/.test(value))
 return t('login.usernameAllDigits');
 if (/^[a-zA-Z]+$/.test(value) && value.length < 6)
 // TEMP_DEV: allow admin user for testing
 return value === 'admin' ? '' : t('login.usernameAllLetters');
 const sensitiveWords = ['root', 'super', 'test', 'guest', 'system', 'master', 'owner', 'null', 'undefined', 'anonymous', 'user', 'demo', 'temp', 'default'];
 // TEMP_DEV: 'admin' removed from sensitive words for testing
 if (sensitiveWords.includes(value.toLowerCase()))
 return t('login.usernameSensitive', { word: value });
 const keywords = ['select', 'insert', 'update', 'delete', 'drop', 'create', 'alter', 'truncate', 'union', 'exec', 'script'];
 if (keywords.some(k => value.toLowerCase().includes(k)))
 return t('login.usernameKeyword');
 if (value.startsWith('_') || value.startsWith('-'))
 return t('login.usernameStartChar');
 if (value.endsWith('_') || value.endsWith('-'))
 return t('login.usernameEndChar');
 if (value.includes('__') || value.includes('--'))
 return t('login.usernameRepeatChar');
 return '';
}
function validateLoginPhone(): string {
 const value = loginForm.value.username.trim();
 if (!value)
 return t('login.phoneRequired');
 if (!/^1[3-9]\d{9}$/.test(value))
 return t('login.phoneInvalid');
 return '';
}
function validateLoginPassword(): string {
 const value = loginForm.value.password;
 if (!value)
 return t('login.passwordRequired');
 // TEMP_DEV: simplified for testing
 if (value.length < 6)
 return t('login.passwordTooShort');
 return '';
}
function validateLoginCaptcha(): string {
 if (!loginForm.value.captcha)
 return t('login.captchaRequired');
 if (!verifyCaptcha(loginForm.value.captcha))
 return t('login.captchaInvalid');
 return '';
}
function validateLoginSmsCode(): string {
 if (!loginForm.value.smsCode)
 return t('login.captchaRequired');
 if (!/^\d{4,6}$/.test(loginForm.value.smsCode))
 return t('login.smsCodeFormat');
 return '';
}
// ========== 注册验证函数 ==========
function validateRegisterPhone(): string {
 const value = registerForm.value.phone.trim();
 if (!value)
 return t('login.phoneRequired');
 if (!/^1[3-9]\d{9}$/.test(value))
 return t('login.phoneInvalid');
 return '';
}
function validateRegisterImageCaptcha(): string {
 if (!registerForm.value.imageCaptcha)
 return t('login.imageCaptchaRequired');
 return '';
}
function validateRegisterSmsCode(): string {
 if (!registerForm.value.smsCode)
 return t('login.smsCodeRequired');
 if (!/^\d{6}$/.test(registerForm.value.smsCode))
 return t('login.smsCodeInvalid');
 return '';
}
function validateRegisterPassword(): string {
 const value = registerForm.value.password;
 if (!value)
 return t('login.passwordRequired');
 if (value.length < 8)
 return t('login.passwordMin8');
 if (value.length > 20)
 return t('login.passwordMax20');
 let hasUpper = false, hasLower = false, hasNumber = false;
 for (const char of value) {
 if (char >= 'A' && char <= 'Z')
 hasUpper = true;
 else if (char >= 'a' && char <= 'z')
 hasLower = true;
 else if (char >= '0' && char <= '9')
 hasNumber = true;
 }
 if (!hasUpper || !hasLower || !hasNumber)
 return t('login.passwordComplexity');
 const weakPasswords = ['123456', '12345678', 'password', 'qwerty', 'abc123', '111111', '123123', 'admin', 'root', 'test', '123456789', '000000'];
 if (weakPasswords.includes(value.toLowerCase()))
 return t('login.passwordTooWeak');
 return '';
}
function validateRegisterConfirmPassword(): string {
 if (!registerForm.value.confirmPassword)
 return t('login.confirmPasswordRequired');
 if (registerForm.value.confirmPassword !== registerForm.value.password)
 return t('login.passwordMismatch');
 return '';
}
// ========== 邮箱注册验证函数 ==========
function validateEmailRegisterEmail(): string {
  const value = registerForm.value.emailRegisterEmail.trim();
  if (!value) return t('login.emailRequired');
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) return t('login.emailInvalid');
  return '';
}
function validateEmailRegisterPassword(): string {
  const value = registerForm.value.password;
  if (!value) return t('login.passwordRequired');
  if (value.length < 8) return t('login.passwordMin8');
  if (value.length > 20) return t('login.passwordMax20');
  let hasUpper = false, hasLower = false, hasNumber = false;
  for (const char of value) {
    if (char >= 'A' && char <= 'Z') hasUpper = true;
    else if (char >= 'a' && char <= 'z') hasLower = true;
    else if (char >= '0' && char <= '9') hasNumber = true;
  }
  if (!hasUpper || !hasLower || !hasNumber) return t('login.passwordComplexity');
  return '';
}
function validateEmailRegisterConfirmPassword(): string {
  if (!registerForm.value.confirmPassword) return t('login.confirmPasswordRequired');
  if (registerForm.value.confirmPassword !== registerForm.value.password) return t('login.passwordMismatch');
  return '';
}
// ========== 失焦验证 ==========
function onLoginUsernameBlur() {
 loginErrors.value.username = loginType.value === 'phone' ? validateLoginPhone() : validateLoginUsername();
}
function onLoginPasswordBlur() {
 loginErrors.value.password = validateLoginPassword();
}
function onLoginCaptchaBlur() {
 loginErrors.value.captcha = validateLoginCaptcha();
}
function onLoginSmsCodeBlur() {
 loginErrors.value.smsCode = validateLoginSmsCode();
}
function onRegisterPhoneBlur() {
 registerErrors.value.phone = validateRegisterPhone();
}
function onRegisterImageCaptchaBlur() {
 registerErrors.value.imageCaptcha = validateRegisterImageCaptcha();
}
function onRegisterSmsCodeBlur() {
 registerErrors.value.smsCode = validateRegisterSmsCode();
}
function onRegisterPasswordBlur() {
  registerErrors.value.password = validateRegisterPassword();
  computePwdStrength();
}
function computePwdStrength() {
  const v = registerForm.value.password
  if (!v) { registerPwdStrength.value = 0; return }
  let score = 0
  if (v.length >= 8) score++
  if (v.length >= 12) score++
  if (/[a-z]/.test(v)) score++
  if (/[A-Z]/.test(v)) score++
  if (/[0-9]/.test(v)) score++
  if (/[^a-zA-Z0-9]/.test(v)) score++
  registerPwdStrength.value = Math.min(score, 4)
}
function onRegisterConfirmPasswordBlur() {
 registerErrors.value.confirmPassword = validateRegisterConfirmPassword();
}
// ========== 发送短信验证码 ==========
async function sendLoginSmsCode() {
 if (loginType.value === 'phone') {
 loginErrors.value.username = validateLoginPhone();
 if (loginErrors.value.username)
 return;
 }
 try {
 const response = await fetch('/api/v1/auth/send-sms-code', {
 method: 'POST',
 headers: { 'Content-Type': 'application/json' },
 body: JSON.stringify({ phone: loginForm.value.username })
 });
 const data = await response.json();
 if (data.success) {
 ElMessage.success(data.message);
 loginSmsCountdown.value = 60;
 startLoginSmsCountdown();
 }
 else {
 ElMessage.error(data.message);
 }
 }
 catch {
 ElMessage.error(t('login.sendCodeFailed'));
 }
}
async function sendRegisterSmsCode() {
 registerErrors.value.phone = validateRegisterPhone();
 registerErrors.value.imageCaptcha = validateRegisterImageCaptcha();
 if (registerErrors.value.phone || registerErrors.value.imageCaptcha)
 return;
 try {
 const response = await fetch('/api/v1/auth/send-sms-code', {
 method: 'POST',
 headers: { 'Content-Type': 'application/json' },
 body: JSON.stringify({
 phone: registerForm.value.phone,
 captcha: `${captchaKey.value}:${registerForm.value.imageCaptcha}`
 })
 });
 const data = await response.json();
 if (data.success) {
 ElMessage.success(data.message);
 registerSmsCountdown.value = 60;
 startRegisterSmsCountdown();
 registerForm.value.imageCaptcha = '';
 refreshRegisterCaptcha();
 }
 else {
 ElMessage.error(data.message);
 refreshRegisterCaptcha();
 }
 }
 catch {
 ElMessage.error(t('login.sendCodeFailed'));
 }
}
function startLoginSmsCountdown() {
 const timer = setInterval(() => {
 loginSmsCountdown.value--;
 if (loginSmsCountdown.value <= 0) {
 clearInterval(timer);
 }
 }, 1000);
}
function startRegisterSmsCountdown() {
 const timer = setInterval(() => {
 registerSmsCountdown.value--;
 if (registerSmsCountdown.value <= 0) {
 clearInterval(timer);
 }
 }, 1000);
}
// ========== 登录处理 ==========
async function handleLogin() {
  loading.value = true;
  try {
    let result: { success: boolean; needRegister?: boolean; message?: string } = { success: false };
    if (loginType.value === 'phone') {
      loginErrors.value.username = validateLoginPhone();
      if (loginErrors.value.username) { loading.value = false; return; }
      loginErrors.value.smsCode = validateLoginSmsCode();
      if (loginErrors.value.smsCode) { loading.value = false; return; }
      result = await userStore.loginByPhone(loginForm.value.username, loginForm.value.smsCode);
    }
    else {
      loginErrors.value.username = validateLoginUsername();
      if (loginErrors.value.username) { loading.value = false; return; }
      loginErrors.value.password = validateLoginPassword();
      if (loginErrors.value.password) { loading.value = false; return; }
      loginErrors.value.captcha = validateLoginCaptcha();
      if (loginErrors.value.captcha) {
        refreshLoginCaptcha();
        loading.value = false;
        return;
      }
      result = await userStore.loginByUsername(loginForm.value.username, loginForm.value.password);
    }
    if (result.success) {
      ElMessage.success(t('login.loginSuccess'));
      if (rememberMe.value) {
        localStorage.setItem('remember_me', 'true');
      }
      router.push('/dashboard');
    }
    else {
      if (result.needRegister) {
        ElMessage.warning(result.message || t('login.needRegister'));
        setTimeout(() => {
          currentView.value = 'register';
        }, 1500);
      } else {
        ElMessage.error(result.message || t('login.loginFailed'));
      }
      if (loginType.value === 'username') {
        refreshLoginCaptcha();
      }
    }
  }
  finally {
    loading.value = false;
  }
}
// ========== 注册处理 ==========
async function handleRegister() {
  // 邮箱注册模式
  if (registerMode.value === 'email') {
    const emailErr = validateEmailRegisterEmail();
    const pwdErr = validateEmailRegisterPassword();
    const confirmErr = validateEmailRegisterConfirmPassword();
    if (emailErr || pwdErr || confirmErr) {
      if (emailErr) ElMessage.error(emailErr);
      else if (pwdErr) ElMessage.error(pwdErr);
      else if (confirmErr) ElMessage.error(confirmErr);
      return;
    }
    if (!registerForm.value.agreeTerms) {
      showAgreeModal.value = true;
      return;
    }
    loading.value = true;
    try {
      const response = await fetch('/api/v1/auth/register/email', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: registerForm.value.emailRegisterEmail,
          password: registerForm.value.password,
          username: registerForm.value.emailRegisterUsername || undefined,
          nickname: registerForm.value.emailRegisterNickname || undefined
        })
      });
      const data = await response.json();
      if (response.ok && data.success) {
        ElMessage.success(t('login.registerSuccess'));
        const loginResult = await userStore.loginByUsername(
          registerForm.value.emailRegisterUsername || registerForm.value.emailRegisterEmail.split('@')[0],
          registerForm.value.password
        );
        if (loginResult.success) {
          setTimeout(() => { router.push('/dashboard'); }, 500);
        } else {
          ElMessage.warning(t('login.autoLoginFailed'));
          switchView('login');
        }
      } else {
        if (data.need_login) {
          ElMessage.warning(data.message || t('login.accountExists'));
          setTimeout(() => { currentView.value = 'login'; }, 1500);
        } else {
          ElMessage.error(data.message || data.detail || t('login.registerFailed'));
        }
      }
    } catch (error: any) {
      console.error('注册失败:', error);
      ElMessage.error(error?.response?.data?.message || error?.message || t('login.registerFailedRetry'));
    } finally {
      loading.value = false;
    }
    return;
  }
  
  // 手机号注册模式（精简流程 - 仅手机号+验证码+密码）
  // 验证所有字段
  registerErrors.value.phone = validateRegisterPhone();
  registerErrors.value.imageCaptcha = validateRegisterImageCaptcha();
  registerErrors.value.smsCode = validateRegisterSmsCode();
  registerErrors.value.password = validateRegisterPassword();
  registerErrors.value.confirmPassword = validateRegisterConfirmPassword();
  // 检查是否有错误
  const hasErrors = registerErrors.value.phone || registerErrors.value.imageCaptcha || 
    registerErrors.value.smsCode || registerErrors.value.password || 
    registerErrors.value.confirmPassword;
  if (hasErrors)
    return;
  
  // 如果未勾选协议，弹出确认弹窗
  if (!registerForm.value.agreeTerms) {
    showAgreeModal.value = true;
    return;
  }
  loading.value = true;
  try {
    const response = await fetch('/api/v1/auth/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        phone: registerForm.value.phone,
        sms_code: registerForm.value.smsCode,
        password: registerForm.value.password
      })
    });
    const data = await response.json();
    if (response.ok) {
      if (data.success) {
        ElMessage.success(t('login.registerSuccess'));
        // 自动登录 - 使用手机号作为用户名
        const loginResult = await userStore.loginByUsername(registerForm.value.phone, registerForm.value.password);
        if (loginResult.success) {
          setTimeout(() => {
            router.push('/dashboard');
          }, 500);
        } else {
          ElMessage.warning(t('login.autoLoginFailed'));
          switchView('login');
        }
      } else {
        if (data.need_login) {
          ElMessage.warning(data.message || t('login.accountExists'));
          setTimeout(() => {
            currentView.value = 'login';
          }, 1500);
        } else {
          ElMessage.error(data.message || t('login.registerFailed'));
        }
      }
    } else {
      const errorMessage = data.message || data.detail || t('login.registerFailedStatus', { status: response.status });
      if (data.need_login) {
        ElMessage.warning(errorMessage || t('login.accountExists'));
        setTimeout(() => {
          currentView.value = 'login';
        }, 1500);
      } else {
        ElMessage.error(errorMessage);
      }
    }
  } catch (error: any) {
    console.error('注册失败:', error);
    const errorMsg = error?.response?.data?.message || error?.response?.data?.detail || error?.message || t('login.registerFailedRetry');
    ElMessage.error(errorMsg);
  } finally {
    loading.value = false;
  }
}
// ========== 协议弹窗处理 ==========
function handleAgreeModalConfirm() {
 // 用户点击"是"，自动勾选协议并继续注册
 registerForm.value.agreeTerms = true;
 showAgreeModal.value = false;
 // 继续注册流程
 handleRegister();
}
function handleAgreeModalCancel() {
 // 用户点击"否"，关闭弹窗，保留填写内容
 showAgreeModal.value = false;
}
function openTermsModal() {
 activeModalTab.value = 'terms';
 showTermsModal.value = true;
}
function openPrivacyModal() {
 activeModalTab.value = 'privacy';
 showPrivacyModal.value = true;
}
function closeTermsModal() {
 showTermsModal.value = false;
 showPrivacyModal.value = false;
}
onMounted(() => {
 refreshLoginCaptcha();
});
</script>

<template>
  <div class="login-container">
    <div class="login-left">
      <header class="login-topbar">
        <span class="topbar-mark" aria-hidden="true"><i></i><i></i><i></i></span>
        <span class="topbar-name">{{ t('app.name') }}</span>
      </header>

      <div class="brand-section">
        <div class="logo-text">
          <h1>{{ t('login.brandTitle') }}</h1>
          <p>{{ t('login.brandSubtitle') }}</p>
        </div>
      </div>

      <div class="feature-section">
        <div class="feature-item">
          <span class="feature-index">01</span>
          <div class="feature-content">
            <h3>{{ t('login.featureGenerate') }}</h3>
            <p>{{ t('login.featureGenerateDesc') }}</p>
          </div>
        </div>
        <div class="feature-item">
          <span class="feature-index">02</span>
          <div class="feature-content">
            <h3>{{ t('login.featureCoverage') }}</h3>
            <p>{{ t('login.featureCoverageDesc') }}</p>
          </div>
        </div>
        <div class="feature-item">
          <span class="feature-index">03</span>
          <div class="feature-content">
            <h3>{{ t('login.featureEfficiency') }}</h3>
            <p>{{ t('login.featureEfficiencyDesc') }}</p>
          </div>
        </div>
      </div>

      <dl class="fact-row">
        <div class="fact">
          <dt>{{ t('login.factFormats') }}</dt>
          <dd>{{ t('login.factFormatsValue') }}</dd>
        </div>
        <div class="fact">
          <dt>{{ t('login.factChecks') }}</dt>
          <dd>{{ t('login.factChecksValue') }}</dd>
        </div>
      </dl>
    </div>
    
    <div class="login-right">
      <div class="login-card-wrapper">
        <div class="login-card">
          <!-- 标签切换 -->
          <div class="tab-container">
            <button 
              class="tab-btn" 
              :class="{ active: currentView === 'login' }"
              @click="switchView('login')"
            >
              {{ t('nav.login') }}
            </button>
            <button 
              class="tab-btn" 
              :class="{ active: currentView === 'register' }"
              @click="switchView('register')"
            >
              {{ t('login.register') }}
            </button>
          </div>
          
          <!-- 登录表单 -->
          <template v-if="currentView === 'login'">
            <div class="card-header">
              <h2 class="card-title">{{ t('login.welcomeBack') }}</h2>
              <p class="card-subtitle">{{ t('login.subtitle') }}</p>
            </div>
            
            <form @submit.prevent="handleLogin" class="login-form">
              <!-- 用户名/手机号输入 -->
              <div class="form-group">
                <div class="input-wrapper">
                  <input 
                    v-model="loginForm.username" 
                    type="text" 
                    :placeholder="loginType === 'phone' ? t('login.phonePlaceholder') : t('login.usernamePlaceholder')" 
                    class="form-input username-input" 
                    :class="{ 'error': loginErrors.username }"
                    autofocus 
                    @blur="onLoginUsernameBlur"
                  />
                </div>
                <span v-if="loginErrors.username" class="error-message">{{ loginErrors.username }}</span>
              </div>
              
              <!-- 密码输入 -->
              <div class="form-group" v-if="loginType === 'username'">
                <div class="input-wrapper pwd-wrapper">
                  <input 
                    v-model="loginForm.password" 
                    :type="showLoginPwd ? 'text' : 'password'" 
                    :placeholder="t('login.passwordPlaceholder')" 
                    class="form-input password-input" 
                    :class="{ 'error': loginErrors.password }"
                    @blur="onLoginPasswordBlur"
                  />
                  <button type="button" class="pwd-toggle-btn" @click="showLoginPwd = !showLoginPwd" :title="showLoginPwd ? t('login.hidePassword') : t('login.showPassword')">
                    <component :is="showLoginPwd ? icons.EyeOffIcon : icons.EyeIcon" class="pwd-toggle-icon" />
                  </button>
                </div>
                <span v-if="loginErrors.password" class="error-message">{{ loginErrors.password }}</span>
              </div>
              
              <!-- 验证码输入 -->
              <div class="form-group">
                <div class="input-wrapper captcha-wrapper">
                  <template v-if="loginType === 'phone'">
                    <input 
                      v-model="loginForm.smsCode" 
                      type="text" 
                      :placeholder="t('login.captchaPlaceholder')" 
                      class="form-input captcha-input" 
                      :class="{ 'error': loginErrors.smsCode }"
                      @blur="onLoginSmsCodeBlur"
                    />
                    <button 
                      type="button" 
                      class="send-code-btn" 
                      :disabled="loginSmsCountdown > 0" 
                      @click="sendLoginSmsCode"
                    >
                      {{ loginSmsCountdown > 0 ? `${loginSmsCountdown}s` : t('login.getCode') }}
                    </button>
                  </template>
                  <template v-else>
                    <input 
                      v-model="loginForm.captcha" 
                      type="text" 
                      :placeholder="t('login.captchaPlaceholder')" 
                      class="form-input captcha-input" 
                      :class="{ 'error': loginErrors.captcha }"
                      @blur="onLoginCaptchaBlur"
                    />
                    <div class="captcha-box" @click="refreshLoginCaptcha">
                      <img :src="loginCaptchaImage" :alt="t('login.captchaAlt')" class="captcha-img" />
                    </div>
                  </template>
                </div>
                <span v-if="loginErrors.captcha || loginErrors.smsCode" class="error-message">
                  {{ loginErrors.captcha || loginErrors.smsCode }}
                </span>
              </div>
              
              <!-- 登录方式切换链接 -->
              <div class="login-type-switch">
                <span class="switch-hint">{{ t('login.otherLoginMethods') }}</span>
                <a 
                  v-for="option in loginOptions.filter(o => o.value !== loginType)" 
                  :key="option.value"
                  href="javascript:void(0)" 
                  class="switch-link"
                  @click="switchLoginType(option.value as LoginType)"
                >
                  {{ t(option.labelKey) }}
                </a>
              </div>
              
              <!-- 记住我 & 忘记密码 -->
              <div class="login-extra">
                <label class="remember-me">
                  <input v-model="rememberMe" type="checkbox" class="remember-checkbox" />
                  <span class="remember-text">{{ t('login.rememberMe') }}</span>
                </label>
                <a href="javascript:void(0)" class="forgot-pwd-link" @click="ElMessage.info(t('login.contactAdminReset'))">{{ t('login.forgotPassword') }}</a>
              </div>
              
              <button type="submit" class="login-btn" :disabled="loading">
                <span v-if="!loading">{{ t('login.loginButton') }}</span>
                <span v-else class="loading-state">
                  <span class="loading-spinner"></span>
                  {{ t('login.loggingIn') }}
                </span>
              </button>
            </form>

            <!-- 跳过登录：以访客身份直接浏览 -->
            <div class="skip-login">
              <div class="skip-login__rule">
                <span class="skip-login__line"></span>
                <span class="skip-login__or">{{ t('login.or') }}</span>
                <span class="skip-login__line"></span>
              </div>
              <button
                type="button"
                class="skip-login__btn"
                :disabled="guestLoading"
                @click="handleGuestLogin"
              >
                <span v-if="!guestLoading" class="skip-login__label">
                  {{ t('login.skipLogin') }}
                  <span class="skip-login__arrow" aria-hidden="true">→</span>
                </span>
                <span v-else class="loading-state">
                  <span class="loading-spinner"></span>
                  {{ t('login.skipLoginLoading') }}
                </span>
              </button>
              <p class="skip-login__hint">{{ t('login.skipLoginHint') }}</p>
            </div>
          </template>
          
          <!-- 注册表单 -->
          <template v-else>
            <div class="card-header">
              <h2 class="card-title">{{ t('login.createAccount') }}</h2>
              <p class="card-subtitle">{{ t('login.registerSubtitle') }}</p>
            </div>
            
            <form @submit.prevent="handleRegister" class="register-form">
              <!-- 注册模式选择 -->
              <div class="register-mode-selector">
                <button 
                  type="button" 
                  class="register-mode-btn" 
                  :class="{ active: registerMode === 'phone' }"
                  @click="switchRegisterMode('phone')"
                >
                  {{ t('login.phoneRegister') }}
                </button>
                <button 
                  type="button" 
                  class="register-mode-btn" 
                  :class="{ active: registerMode === 'email' }"
                  @click="switchRegisterMode('email')"
                >
                  {{ t('login.emailRegister') }}
                </button>
              </div>
              
              <!-- 邮箱注册模式 -->
              <template v-if="registerMode === 'email'">
                <!-- 邮箱 -->
                <div class="form-group">
                  <div class="input-wrapper">
                    <input 
                      v-model="registerForm.emailRegisterEmail" 
                      type="email" 
                      :placeholder="t('login.emailPlaceholder')" 
                      class="form-input"
                      @blur="() => { const err = validateEmailRegisterEmail(); if (err) ElMessage.error(err); }"
                    />
                  </div>
                </div>
                <!-- 用户名（可选） -->
                <div class="form-group">
                  <div class="input-wrapper">
                    <input 
                      v-model="registerForm.emailRegisterUsername" 
                      type="text" 
                      :placeholder="t('login.usernameOptionalPlaceholder')" 
                      class="form-input"
                    />
                  </div>
                </div>
                <!-- 昵称（可选） -->
                <div class="form-group">
                  <div class="input-wrapper">
                    <input 
                      v-model="registerForm.emailRegisterNickname" 
                      type="text" 
                      :placeholder="t('login.nicknamePlaceholder')" 
                      class="form-input"
                    />
                  </div>
                </div>
                <!-- 密码 -->
                <div class="form-group">
                  <div class="input-wrapper pwd-wrapper">
                    <input 
                      v-model="registerForm.password" 
                      :type="showRegisterPwd ? 'text' : 'password'" 
                      :placeholder="t('login.emailPasswordPlaceholder')" 
                      class="form-input"
                    />
                    <button type="button" class="pwd-toggle-btn" @click="showRegisterPwd = !showRegisterPwd" :title="showRegisterPwd ? t('login.hidePassword') : t('login.showPassword')">
                      <component :is="showRegisterPwd ? icons.EyeOffIcon : icons.EyeIcon" class="pwd-toggle-icon" />
                    </button>
                  </div>
                  <div v-if="registerForm.password" class="pwd-strength">
                    <div class="pwd-strength-bar">
                      <div class="pwd-strength-fill" :class="'pwd-strength-' + registerPwdStrength" :style="{ width: (registerPwdStrength / 4 * 100) + '%' }"></div>
                    </div>
                    <span class="pwd-strength-text" v-if="registerPwdStrength === 0">{{ t('login.pwdWeak') }}</span>
                    <span class="pwd-strength-text" v-else-if="registerPwdStrength <= 2">{{ t('login.pwdFair') }}</span>
                    <span class="pwd-strength-text" v-else-if="registerPwdStrength === 3">{{ t('login.pwdStrong') }}</span>
                    <span class="pwd-strength-text" v-else>{{ t('login.pwdVeryStrong') }}</span>
                  </div>
                </div>
                <!-- 确认密码 -->
                <div class="form-group">
                  <div class="input-wrapper pwd-wrapper">
                    <input 
                      v-model="registerForm.confirmPassword" 
                      :type="showRegisterConfirmPwd ? 'text' : 'password'" 
                      :placeholder="t('login.confirmPasswordPlaceholder')" 
                      class="form-input"
                    />
                    <button type="button" class="pwd-toggle-btn" @click="showRegisterConfirmPwd = !showRegisterConfirmPwd" :title="showRegisterConfirmPwd ? t('login.hidePassword') : t('login.showPassword')">
                      <component :is="showRegisterConfirmPwd ? icons.EyeOffIcon : icons.EyeIcon" class="pwd-toggle-icon" />
                    </button>
                  </div>
                </div>
              </template>
              
              <!-- 手机号注册模式（微信风格精简流程） -->
              <template v-if="registerMode === 'phone'">
              <!-- 手机号 -->
              <div class="form-group">
                <div class="input-wrapper">
                  <input 
                    v-model="registerForm.phone" 
                    type="text" 
                    :placeholder="t('login.phonePlaceholder')" 
                    class="form-input" 
                    :class="{ 'error': registerErrors.phone }"
                    maxlength="11"
                    @blur="onRegisterPhoneBlur"
                  />
                </div>
                <span v-if="registerErrors.phone" class="error-message">{{ registerErrors.phone }}</span>
              </div>
              
              <!-- 短信验证码 -->
              <div class="form-group">
                <div class="input-wrapper captcha-wrapper">
                  <input 
                    v-model="registerForm.smsCode" 
                    type="text" 
                    :placeholder="t('login.captchaPlaceholder')" 
                    class="form-input captcha-input" 
                    :class="{ 'error': registerErrors.smsCode }"
                    maxlength="6"
                    @blur="onRegisterSmsCodeBlur"
                  />
                  <button 
                    type="button" 
                    class="send-code-btn" 
                    :disabled="registerSmsCountdown > 0 || !registerForm.phone || !registerForm.imageCaptcha" 
                    @click="sendRegisterSmsCode"
                  >
                    {{ registerSmsCountdown > 0 ? `${registerSmsCountdown}s` : t('login.getCode') }}
                  </button>
                </div>
                <span v-if="registerErrors.smsCode" class="error-message">{{ registerErrors.smsCode }}</span>
              </div>
              
              <!-- 图形验证码 -->
              <div class="form-group">
                <div class="input-wrapper captcha-wrapper">
                  <input 
                    v-model="registerForm.imageCaptcha" 
                    type="text" 
                    :placeholder="t('login.imageCaptchaPlaceholder')" 
                    class="form-input captcha-input" 
                    :class="{ 'error': registerErrors.imageCaptcha }"
                    maxlength="4"
                    @blur="onRegisterImageCaptchaBlur"
                  />
                  <div class="captcha-box" @click="refreshRegisterCaptcha">
                    <img v-if="registerCaptchaImage" :src="registerCaptchaImage" :alt="t('login.captchaAlt')" class="captcha-img" />
                    <span v-else class="captcha-placeholder">{{ t('login.clickToGet') }}</span>
                  </div>
                </div>
                <span v-if="registerErrors.imageCaptcha" class="error-message">{{ registerErrors.imageCaptcha }}</span>
              </div>
              
              <!-- 密码 -->
              <div class="form-group">
                <div class="input-wrapper pwd-wrapper">
                  <input 
                    v-model="registerForm.password" 
                    :type="showRegisterPwd ? 'text' : 'password'" 
                    :placeholder="t('login.setPasswordPlaceholder')" 
                    class="form-input" 
                    :class="{ 'error': registerErrors.password }"
                    @blur="onRegisterPasswordBlur"
                  />
                  <button type="button" class="pwd-toggle-btn" @click="showRegisterPwd = !showRegisterPwd" :title="showRegisterPwd ? t('login.hidePassword') : t('login.showPassword')">
                    <component :is="showRegisterPwd ? icons.EyeOffIcon : icons.EyeIcon" class="pwd-toggle-icon" />
                  </button>
                </div>
                <span v-if="registerErrors.password" class="error-message">{{ registerErrors.password }}</span>
                <div v-if="registerForm.password" class="pwd-strength">
                  <div class="pwd-strength-bar">
                    <div class="pwd-strength-fill" :class="'pwd-strength-' + registerPwdStrength" :style="{ width: (registerPwdStrength / 4 * 100) + '%' }"></div>
                  </div>
                    <span class="pwd-strength-text" v-if="registerPwdStrength === 0">{{ t('login.pwdWeak') }}</span>
                    <span class="pwd-strength-text" v-else-if="registerPwdStrength <= 2">{{ t('login.pwdFair') }}</span>
                    <span class="pwd-strength-text" v-else-if="registerPwdStrength === 3">{{ t('login.pwdStrong') }}</span>
                    <span class="pwd-strength-text" v-else>{{ t('login.pwdVeryStrong') }}</span>
                </div>
              </div>
              
              <!-- 确认密码 -->
              <div class="form-group">
                <div class="input-wrapper pwd-wrapper">
                  <input 
                    v-model="registerForm.confirmPassword" 
                    :type="showRegisterConfirmPwd ? 'text' : 'password'" 
                    :placeholder="t('login.confirmPasswordPlaceholder')" 
                    class="form-input" 
                    :class="{ 'error': registerErrors.confirmPassword }"
                    @blur="onRegisterConfirmPasswordBlur"
                  />
                  <button type="button" class="pwd-toggle-btn" @click="showRegisterConfirmPwd = !showRegisterConfirmPwd" :title="showRegisterConfirmPwd ? t('login.hidePassword') : t('login.showPassword')">
                    <component :is="showRegisterConfirmPwd ? icons.EyeOffIcon : icons.EyeIcon" class="pwd-toggle-icon" />
                  </button>
                </div>
                <span v-if="registerErrors.confirmPassword" class="error-message">{{ registerErrors.confirmPassword }}</span>
              </div>
              </template>
              <!-- 协议勾选 -->
              <div class="form-group terms-group">
                <label class="terms-label">
                  <input 
                    v-model="registerForm.agreeTerms" 
                    type="checkbox" 
                    class="terms-checkbox"
                  />
                  <span class="terms-text">
                    {{ t('login.agreePrefix') }}
                    <a href="#" class="terms-link" @click.prevent="openTermsModal">{{ t('login.termsOfService') }}</a>
                    {{ t('login.and') }}
                    <a href="#" class="terms-link" @click.prevent="openPrivacyModal">{{ t('login.privacyPolicy') }}</a>
                  </span>
                </label>
                <span v-if="registerErrors.agreeTerms" class="error-message terms-error">{{ registerErrors.agreeTerms }}</span>
              </div>
              
              <button type="submit" class="register-btn" :disabled="loading">
                <span v-if="!loading">{{ t('login.register') }}</span>
                <span v-else class="loading-state">
                  <span class="loading-spinner"></span>
                  {{ t('login.registering') }}
                </span>
              </button>
              
              <!-- 已有账号引导 -->
              <div class="login-switch-hint">
                <span>{{ t('login.haveAccount') }}</span>
                <a href="javascript:void(0)" @click="switchView('login')">{{ t('login.goLogin') }}</a>
              </div>
            </form>
          </template>
        </div>
      </div>
    </div>
    
    <!-- 协议确认弹窗 -->
    <div v-if="showAgreeModal" class="modal-overlay" @click.self="handleAgreeModalCancel">
      <div class="modal-content agree-modal">
        <div class="modal-header">
          <h3>{{ t('login.tip') }}</h3>
        </div>
        <div class="modal-body">
          <p>{{ t('login.agreeLead') }} <a href="#" @click.prevent="openTermsModal" class="link">{{ t('login.termsOfService') }}</a> {{ t('login.and') }} <a href="#" @click.prevent="openPrivacyModal" class="link">{{ t('login.privacyPolicy') }}</a></p>
          <p>{{ t('login.agreeQuestion') }}</p>
        </div>
        <div class="modal-footer">
          <button class="modal-btn cancel-btn" @click="handleAgreeModalCancel">{{ t('common.no') }}</button>
          <button class="modal-btn confirm-btn" @click="handleAgreeModalConfirm">{{ t('common.yes') }}</button>
        </div>
      </div>
    </div>
    
    <!-- 用户服务协议弹窗 -->
    <div v-if="showTermsModal || showPrivacyModal" class="modal-overlay" @click.self="closeTermsModal">
      <div class="modal-content terms-modal">
        <div class="modal-header">
          <h3>{{ activeModalTab === 'terms' ? t('login.termsOfService') : t('login.privacyPolicy') }}</h3>
          <button class="close-btn" @click="closeTermsModal">×</button>
        </div>
        <div class="modal-body terms-body">
          <div v-if="activeModalTab === 'terms'" class="terms-content">
            <h4>{{ t('login.terms.s1Title') }}</h4>
            <p>{{ t('login.terms.s1Body') }}</p>
            
            <h4>{{ t('login.terms.s2Title') }}</h4>
            <p>{{ t('login.terms.s2p1') }}</p>
            <p>{{ t('login.terms.s2p2') }}</p>
            <p>{{ t('login.terms.s2p3') }}</p>
            
            <h4>{{ t('login.terms.s3Title') }}</h4>
            <p>{{ t('login.terms.s3p1') }}</p>
            <p>{{ t('login.terms.s3p2') }}</p>
            <p>{{ t('login.terms.s3p3') }}</p>
            
            <h4>{{ t('login.terms.s4Title') }}</h4>
            <p>{{ t('login.terms.s4Body') }}</p>
            
            <h4>{{ t('login.terms.s5Title') }}</h4>
            <p>{{ t('login.terms.s5Body') }}</p>
            
            <h4>{{ t('login.terms.s6Title') }}</h4>
            <p>{{ t('login.terms.s6Body') }}</p>
          </div>
          
          <div v-else class="terms-content">
            <h4>{{ t('login.privacy.s1Title') }}</h4>
            <p>{{ t('login.privacy.s1Body') }}</p>
            
            <h4>{{ t('login.privacy.s2Title') }}</h4>
            <p>{{ t('login.privacy.s2p1') }}</p>
            <p>{{ t('login.privacy.s2p2') }}</p>
            <p>{{ t('login.privacy.s2p3') }}</p>
            
            <h4>{{ t('login.privacy.s3Title') }}</h4>
            <p>{{ t('login.privacy.s3p1') }}</p>
            <p>{{ t('login.privacy.s3p2') }}</p>
            <p>{{ t('login.privacy.s3p3') }}</p>
            
            <h4>{{ t('login.privacy.s4Title') }}</h4>
            <p>{{ t('login.privacy.s4p1') }}</p>
            <p>{{ t('login.privacy.s4p2') }}</p>
            <p>{{ t('login.privacy.s4p3') }}</p>
            
            <h4>{{ t('login.privacy.s5Title') }}</h4>
            <p>{{ t('login.privacy.s5p1') }}</p>
            <p>{{ t('login.privacy.s5p2') }}</p>
            <p>{{ t('login.privacy.s5p3') }}</p>
            
            <h4>{{ t('login.privacy.s6Title') }}</h4>
            <p>{{ t('login.privacy.s6Body') }}</p>
          </div>
        </div>
        <div class="modal-footer">
          <button class="modal-btn confirm-btn" @click="closeTermsModal">{{ t('login.readOk') }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* ==========================================================================
   登录 / 注册 —— 深空分栏
   --------------------------------------------------------------------------
   这是访客看到的第一帧，所以它不能依赖应用外壳，必须自己重述整块画布
   （三处光晕 + 点阵 + 一层线网格）。左栏讲产品，右栏是玻璃凭证卡。
   1024px 以下把左栏收成窄条而不是上下堆叠 —— 注册表单才是任务，不是宣传册。
   ========================================================================== */

.login-container {
  position: relative;
  display: flex;
  min-height: 100vh;
  width: 100%;
  overflow-x: hidden;
  overflow-y: auto;
  background-color: var(--rt-bg);
  background-image:
    radial-gradient(1000px 620px at 8% -10%, rgba(37, 99, 235, 0.34), transparent 62%),
    radial-gradient(860px 560px at 96% 4%, rgba(34, 211, 238, 0.18), transparent 64%),
    radial-gradient(1200px 700px at 56% 116%, rgba(124, 58, 237, 0.2), transparent 62%),
    radial-gradient(var(--rt-grid-dot) 1px, transparent 1px);
  background-size: auto, auto, auto, var(--rt-grid-pitch) var(--rt-grid-pitch);
  background-repeat: no-repeat, no-repeat, no-repeat, repeat;
  background-attachment: fixed;
  color: var(--rt-text);
  font-family: var(--rt-font-family);
  -webkit-font-smoothing: antialiased;
}

/* 线网格（40px）而非点阵，遮罩到中心：登录页是静止的一帧，
   结构化网格读起来像"仪表面板"，点阵会读成壁纸 */
.login-container::before {
  content: '';
  position: absolute;
  inset: 0;
  pointer-events: none;
  background-image: linear-gradient(to right, rgba(120, 170, 255, 0.055) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(120, 170, 255, 0.055) 1px, transparent 1px);
  background-size: 40px 40px;
  -webkit-mask-image: radial-gradient(120% 90% at 50% 30%, #000 0%, transparent 78%);
  mask-image: radial-gradient(120% 90% at 50% 30%, #000 0%, transparent 78%);
}

/* ---- 左栏：产品陈述 ---- */

.login-left {
  position: relative;
  z-index: 1;
  width: 42%;
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 64px 56px 64px 72px;
  color: var(--rt-text);
  overflow: hidden;
  border-right: 1px solid var(--rt-border);
}

/* 品牌区背光：让左栏顶部有光源，而不是一块平黑 */
.login-left::after {
  content: '';
  position: absolute;
  top: -160px;
  left: -120px;
  width: 420px;
  height: 420px;
  background: radial-gradient(circle, rgba(37, 99, 235, 0.28) 0%, transparent 68%);
  pointer-events: none;
  z-index: -1;
}

/* 顶部品牌栏：与参考控制台一致的「标记 + 字标」形式，压在左栏顶端 */
.login-topbar {
  position: absolute;
  top: 34px;
  left: 72px;
  display: flex;
  align-items: center;
  gap: 10px;
}

/* 品牌标记：三根高度递进的竖条，读作"信号/波形" */
.topbar-mark {
  display: inline-flex;
  align-items: flex-end;
  gap: 2.5px;
  height: 14px;
}

.topbar-mark i {
  width: 3px;
  border-radius: 1px;
  background: linear-gradient(180deg, var(--rt-primary-light), var(--rt-accent));
  box-shadow: 0 0 10px -2px rgba(56, 189, 248, 0.9);
}

.topbar-mark i:nth-child(1) {
  height: 8px;
  opacity: 0.75;
}

.topbar-mark i:nth-child(2) {
  height: 14px;
}

.topbar-mark i:nth-child(3) {
  height: 10px;
  opacity: 0.85;
}

.topbar-name {
  font-size: 13.5px;
  font-weight: 600;
  letter-spacing: 0.01em;
  color: var(--rt-text);
}

.brand-section {
  position: relative;
  z-index: 1;
  margin-bottom: 46px;
}

.logo-text h1 {
  font-size: 40px;
  font-weight: 700;
  margin: 0;
  letter-spacing: -1px;
  line-height: 1.16;
  color: var(--rt-text);
  text-shadow: 0 0 34px rgba(96, 165, 250, 0.26);
}

.logo-text p {
  font-size: 14px;
  margin: 14px 0 0;
  line-height: 1.7;
  letter-spacing: 0.01em;
  color: var(--rt-text-3);
}

.feature-section {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.feature-item {
  display: flex;
  align-items: flex-start;
  gap: 18px;
}

/* 序号用等宽字体 + 细分隔线，是参考站点的签名式样 */
.feature-index {
  flex-shrink: 0;
  width: 34px;
  padding-top: 2px;
  font-family: var(--rt-font-mono);
  font-size: 11.5px;
  font-weight: 500;
  letter-spacing: 0.08em;
  color: var(--rt-primary-light);
  opacity: 0.85;
}

.feature-content h3 {
  font-size: 14.5px;
  font-weight: 600;
  margin: 0 0 4px;
  letter-spacing: 0.01em;
  color: var(--rt-text);
}

.feature-content p {
  font-size: 12.5px;
  line-height: 1.65;
  margin: 0;
  color: var(--rt-text-3);
}

/* 底部事实条：等宽读数，替代营销式统计数字 */
.fact-row {
  position: relative;
  z-index: 1;
  display: flex;
  gap: 48px;
  margin: 44px 0 0;
  padding-top: 22px;
  border-top: 1px solid var(--rt-border);
}

.fact dt {
  font-size: 11.5px;
  letter-spacing: 0.06em;
  color: var(--rt-text-3);
}

.fact dd {
  margin: 7px 0 0;
  font-family: var(--rt-font-mono);
  font-size: 13px;
  font-weight: 500;
  color: var(--rt-text-2);
}

/* ---- 右栏：凭证卡 ---- */

.login-right {
  position: relative;
  z-index: 1;
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 48px 32px;
}

.login-card-wrapper {
  width: 100%;
  max-width: 412px;
  display: flex;
  flex-direction: column;
  align-items: center;
}

/* 玻璃凭证卡：与全站 .rt-panel 同一配方（渐变填充 + 发丝边 + 顶部流光） */
.login-card {
  position: relative;
  width: 100%;
  background-color: rgba(15, 24, 39, 0.72);
  background-image:
    radial-gradient(130% 90% at 0% 0%, rgba(147, 197, 253, 0.1), transparent 58%),
    linear-gradient(
      180deg,
      rgba(255, 255, 255, 0.055) 0%,
      rgba(255, 255, 255, 0.016) 62%,
      rgba(255, 255, 255, 0.008) 100%
    );
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-lg);
  padding: 28px;
  -webkit-backdrop-filter: blur(18px) saturate(150%);
  backdrop-filter: blur(18px) saturate(150%);
  box-shadow: var(--rt-shadow-lg), inset 0 1px 0 rgba(255, 255, 255, 0.08);
}

.login-card::before {
  content: '';
  position: absolute;
  top: -1px;
  left: 12%;
  right: 12%;
  height: 1px;
  border-radius: 1px;
  pointer-events: none;
  opacity: 0.5;
  background: linear-gradient(
    90deg,
    transparent,
    rgba(96, 165, 250, 0.85),
    rgba(34, 211, 238, 0.65),
    transparent
  );
  background-size: 60% 100%;
  background-repeat: no-repeat;
  animation: rt-flow 9s linear infinite;
}

@keyframes rt-flow {
  0% {
    background-position: -60% 0;
  }
  100% {
    background-position: 160% 0;
  }
}

/* ---- 标签切换（分段控件） ---- */

.tab-container {
  display: flex;
  margin-bottom: 24px;
  background: rgba(255, 255, 255, 0.045);
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-md);
  padding: 4px;
}

.tab-btn {
  flex: 1;
  padding: 10px 20px;
  background: transparent;
  border: none;
  border-radius: 7px;
  color: var(--rt-text-3);
  font-size: 14px;
  font-family: inherit;
  font-weight: 500;
  cursor: pointer;
  transition: background var(--rt-transition), color var(--rt-transition),
    box-shadow var(--rt-transition);
}

.tab-btn.active {
  background: var(--rt-primary-soft);
  color: var(--rt-text);
  box-shadow: inset 0 0 0 1px rgba(96, 165, 250, 0.45), 0 0 14px -4px rgba(59, 130, 246, 0.8);
}

.tab-btn:hover:not(.active) {
  color: var(--rt-text-2);
}

/* ---- 卡头 ---- */

.card-header {
  text-align: center;
  margin-bottom: 22px;
}

.card-title {
  font-size: 21px;
  line-height: 28px;
  font-weight: 600;
  letter-spacing: -0.2px;
  color: var(--rt-text);
  margin: 0 0 8px;
  text-shadow: 0 0 24px rgba(96, 165, 250, 0.18);
}

.card-subtitle {
  font-size: 13px;
  color: var(--rt-text-3);
  margin: 0;
}

/* ---- 表单 ---- */

.login-form,
.register-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.form-group {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.input-wrapper {
  position: relative;
  display: flex;
  align-items: center;
}

/* 输入框读作"内凹井"，不是凸起的芯片：浅色填充 + 内阴影 + 1px 描边 */
.form-input {
  width: 100%;
  padding: 12px 14px;
  background: rgba(255, 255, 255, 0.035);
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-md);
  color: var(--rt-text);
  font-size: 13px;
  font-family: inherit;
  outline: none;
  box-shadow: inset 0 1px 0 rgba(0, 0, 0, 0.35);
  transition: border-color var(--rt-transition), box-shadow var(--rt-transition);
}

.form-input::placeholder {
  color: #64748b;
}

.form-input:hover {
  border-color: var(--rt-border-strong);
}

.form-input:focus {
  border-color: rgba(96, 165, 250, 0.75);
  box-shadow: inset 0 1px 0 rgba(0, 0, 0, 0.35), 0 0 18px -6px rgba(59, 130, 246, 0.9);
}

.form-input.error {
  border-color: var(--rt-danger);
}

.form-input.error:focus {
  border-color: var(--rt-danger);
  box-shadow: inset 0 1px 0 rgba(0, 0, 0, 0.35), 0 0 18px -6px rgba(251, 113, 133, 0.8);
}

.error-message {
  display: block;
  color: var(--rt-danger);
  font-size: 12px;
  margin-top: 6px;
  margin-left: 4px;
  line-height: 1.4;
}

.captcha-wrapper {
  display: flex;
  gap: 10px;
}

.captcha-input {
  flex: 1;
}

.captcha-box {
  position: relative;
  width: 110px;
  height: 44px;
  border-radius: var(--rt-radius-md);
  overflow: hidden;
  cursor: pointer;
  border: 1px solid var(--rt-border);
  background: rgba(255, 255, 255, 0.045);
  display: flex;
  align-items: center;
  justify-content: center;
  transition: border-color var(--rt-transition);
}

.captcha-box:hover {
  border-color: var(--rt-primary-border);
}

.captcha-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.captcha-placeholder {
  font-size: 12px;
  color: var(--rt-text-3);
}

.send-code-btn {
  padding: 10px 18px;
  background: var(--rt-primary-soft);
  border: 1px solid var(--rt-primary-border);
  border-radius: var(--rt-radius-md);
  color: var(--rt-primary-light);
  font-size: 13px;
  font-family: inherit;
  font-weight: 500;
  cursor: pointer;
  white-space: nowrap;
  transition: background var(--rt-transition), border-color var(--rt-transition),
    color var(--rt-transition);
}

.send-code-btn:hover:not(:disabled) {
  background: rgba(59, 130, 246, 0.26);
  border-color: rgba(96, 165, 250, 0.55);
  color: #dbeafe;
}

.send-code-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* ---- 密码可见性 ---- */

.pwd-wrapper {
  position: relative;
}

.pwd-toggle-btn {
  position: absolute;
  right: 8px;
  top: 50%;
  transform: translateY(-50%);
  background: none;
  border: none;
  cursor: pointer;
  padding: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--rt-text-3);
  transition: color var(--rt-transition);
  z-index: 1;
}

.pwd-toggle-btn:hover {
  color: var(--rt-primary-light);
}

.pwd-toggle-icon {
  width: 18px;
  height: 18px;
}

/* ---- 密码强度 ---- */

.pwd-strength {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
}

.pwd-strength-bar {
  flex: 1;
  height: 4px;
  background: rgba(255, 255, 255, 0.06);
  border-radius: 2px;
  overflow: hidden;
}

.pwd-strength-fill {
  height: 100%;
  border-radius: 2px;
  transition: width 0.3s ease, background 0.3s ease;
}

.pwd-strength-0 {
  background: var(--rt-danger);
}
.pwd-strength-1 {
  background: var(--rt-warning);
}
.pwd-strength-2 {
  background: var(--rt-warning);
}
.pwd-strength-3 {
  background: var(--rt-success);
}
.pwd-strength-4 {
  background: #10b981;
}

.pwd-strength-text {
  font-size: 11px;
  color: var(--rt-text-3);
  white-space: nowrap;
}

/* ---- 账号类型 / 注册模式选择器 ---- */

.account-type-selector,
.register-mode-selector {
  display: flex;
  gap: 8px;
}

.register-mode-selector {
  margin-bottom: 20px;
}

.account-type-btn,
.register-mode-btn {
  flex: 1;
  padding: 10px 16px;
  background: rgba(255, 255, 255, 0.035);
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-md);
  color: var(--rt-text-3);
  font-size: 13px;
  font-family: inherit;
  font-weight: 500;
  cursor: pointer;
  transition: background var(--rt-transition), border-color var(--rt-transition),
    color var(--rt-transition);
}

.account-type-btn.active,
.register-mode-btn.active {
  background: var(--rt-primary-soft);
  border-color: var(--rt-primary-border);
  color: var(--rt-primary-light);
}

.account-type-btn:hover:not(.active),
.register-mode-btn:hover:not(.active) {
  border-color: var(--rt-border-strong);
  color: var(--rt-text-2);
}

/* ---- 主按钮：全站唯一允许用真渐变的地方 ---- */

.login-btn,
.register-btn {
  margin-top: 8px;
  padding: 13px;
  background-image: var(--rt-gradient-primary);
  border: 1px solid rgba(96, 165, 250, 0.55);
  border-radius: var(--rt-radius-md);
  color: #ffffff;
  font-size: 15px;
  font-family: inherit;
  font-weight: 600;
  cursor: pointer;
  transition: background-image var(--rt-transition), box-shadow var(--rt-transition),
    transform var(--rt-transition);
  box-shadow: 0 6px 20px -8px rgba(37, 99, 235, 0.95), inset 0 1px 0 rgba(255, 255, 255, 0.22);
}

.register-btn {
  margin-top: 12px;
  font-size: 14px;
}

.login-btn:hover:not(:disabled),
.register-btn:hover:not(:disabled) {
  background-image: var(--rt-gradient-primary-hover);
  border-color: rgba(147, 197, 253, 0.75);
  transform: translateY(-1px);
  box-shadow: 0 10px 28px -8px rgba(59, 130, 246, 1), inset 0 1px 0 rgba(255, 255, 255, 0.28);
}

.register-btn:active:not(:disabled) {
  transform: translateY(0);
}

.login-btn:disabled,
.register-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
  box-shadow: none;
}

.loading-state {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.loading-spinner {
  width: 16px;
  height: 16px;
  border: 2px solid rgba(255, 255, 255, 0.3);
  border-top-color: #ffffff;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

/* ---- 切换链接 / 记住我 / 协议 ---- */

.login-type-switch {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid var(--rt-divider);
}

.switch-hint {
  font-size: 12px;
  color: var(--rt-text-3);
}

.switch-link {
  font-size: 12px;
  color: var(--rt-primary-light);
  text-decoration: none;
  transition: color var(--rt-transition);
}

.switch-link:hover {
  color: #93c5fd;
  text-decoration: underline;
}

.login-extra {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 4px;
}

.remember-me {
  display: flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
}

.remember-checkbox {
  width: 14px;
  height: 14px;
  accent-color: var(--rt-primary);
  cursor: pointer;
}

.remember-text {
  font-size: 12px;
  color: var(--rt-text-2);
  user-select: none;
}

.forgot-pwd-link {
  font-size: 12px;
  color: var(--rt-primary-light);
  text-decoration: none;
  transition: color var(--rt-transition);
}

.forgot-pwd-link:hover {
  color: #93c5fd;
  text-decoration: underline;
}

.login-switch-hint {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  margin-top: 12px;
  padding-top: 14px;
  border-top: 1px solid var(--rt-divider);
  font-size: 13px;
  color: var(--rt-text-3);
}

/* ---- 跳过登录：次要入口，读作"仪器上的备用通道"，不与主按钮抢注意力 ---- */
.skip-login {
  margin-top: 18px;
}

.skip-login__rule {
  display: flex;
  align-items: center;
  gap: 10px;
}

.skip-login__line {
  flex: 1;
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--rt-border), transparent);
}

.skip-login__or {
  font-family: var(--rt-font-mono);
  font-size: 10.5px;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--rt-text-3);
  opacity: 0.8;
}

.skip-login__btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  margin-top: 12px;
  padding: 11px;
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-md);
  color: var(--rt-text-2);
  font-size: 13.5px;
  font-family: inherit;
  font-weight: 500;
  cursor: pointer;
  transition: border-color var(--rt-transition), color var(--rt-transition),
    background var(--rt-transition), box-shadow var(--rt-transition);
}

.skip-login__btn:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.06);
  border-color: var(--rt-primary-border);
  color: var(--rt-text);
  box-shadow: 0 0 22px -10px rgba(59, 130, 246, 0.9);
}

.skip-login__btn:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

.skip-login__label {
  display: inline-flex;
  align-items: center;
  gap: 7px;
}

.skip-login__arrow {
  font-family: var(--rt-font-mono);
  color: var(--rt-primary-light);
  transition: transform var(--rt-transition);
}

.skip-login__btn:hover:not(:disabled) .skip-login__arrow {
  transform: translateX(3px);
}

.skip-login__hint {
  margin: 9px 0 0;
  font-size: 11.5px;
  line-height: 1.6;
  text-align: center;
  color: var(--rt-text-3);
  opacity: 0.85;
}

.login-switch-hint a {
  color: var(--rt-primary-light);
  text-decoration: none;
  font-weight: 500;
  transition: color var(--rt-transition);
}

.login-switch-hint a:hover {
  color: #93c5fd;
  text-decoration: underline;
}

.terms-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.terms-label {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  cursor: pointer;
}

.terms-checkbox {
  margin-top: 2px;
  width: 14px;
  height: 14px;
  accent-color: var(--rt-primary);
}

.terms-text {
  font-size: 12px;
  color: var(--rt-text-2);
  line-height: 1.5;
}

.terms-link {
  color: var(--rt-primary-light);
  text-decoration: none;
}

.terms-link:hover {
  text-decoration: underline;
}

.terms-error {
  margin-left: 22px;
}

.card-footer {
  margin-top: 20px;
  text-align: center;
}

.tips {
  font-size: 12px;
  color: var(--rt-text-3);
  margin: 0;
}

.copyright {
  margin-top: 24px;
  font-size: 12px;
  color: var(--rt-text-3);
}

/* ---- 弹窗：压在画布光晕之上，必须实底 ---- */

.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(3, 6, 13, 0.72);
  -webkit-backdrop-filter: blur(3px);
  backdrop-filter: blur(3px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 20px;
}

.modal-content {
  background: #0e1726;
  border: 1px solid var(--rt-border-strong);
  border-radius: var(--rt-radius-lg);
  box-shadow: 0 40px 90px -30px rgba(0, 0, 0, 1), inset 0 1px 0 rgba(255, 255, 255, 0.07);
  max-width: 480px;
  width: 100%;
  overflow: hidden;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 18px 24px;
  border-bottom: 1px solid var(--rt-divider);
  background: rgba(255, 255, 255, 0.02);
}

.modal-header h3 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--rt-text);
}

.close-btn {
  width: 28px;
  height: 28px;
  border: none;
  background: transparent;
  font-size: 24px;
  line-height: 1;
  color: var(--rt-text-3);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: var(--rt-radius-sm);
  transition: color var(--rt-transition), background var(--rt-transition);
}

.close-btn:hover {
  color: var(--rt-text);
  background: var(--rt-glass);
}

.modal-body {
  padding: 24px;
}

.modal-body p {
  margin: 0 0 12px 0;
  font-size: 14px;
  color: var(--rt-text-2);
  line-height: 1.6;
}

.modal-body .link {
  color: var(--rt-primary-light);
  text-decoration: none;
}

.modal-body .link:hover {
  text-decoration: underline;
}

.modal-footer {
  display: flex;
  gap: 12px;
  padding: 16px 24px;
  border-top: 1px solid var(--rt-divider);
  justify-content: flex-end;
}

.modal-btn {
  padding: 10px 24px;
  border-radius: var(--rt-radius-md);
  font-size: 14px;
  font-family: inherit;
  font-weight: 500;
  cursor: pointer;
  transition: background var(--rt-transition), border-color var(--rt-transition);
}

.modal-btn.cancel-btn {
  background: transparent;
  border: 1px solid var(--rt-border);
  color: var(--rt-text-2);
}

.modal-btn.cancel-btn:hover {
  background: var(--rt-surface-hover);
  border-color: var(--rt-border-strong);
  color: var(--rt-text);
}

.modal-btn.confirm-btn {
  background-image: var(--rt-gradient-primary);
  border: 1px solid rgba(96, 165, 250, 0.55);
  color: #ffffff;
  box-shadow: 0 6px 20px -8px rgba(37, 99, 235, 0.95);
}

.modal-btn.confirm-btn:hover {
  background-image: var(--rt-gradient-primary-hover);
  border-color: rgba(147, 197, 253, 0.75);
}

.terms-modal {
  max-width: 600px;
  max-height: 80vh;
  display: flex;
  flex-direction: column;
}

.terms-body {
  flex: 1;
  overflow-y: auto;
  max-height: 50vh;
}

.terms-content {
  font-size: 13px;
  color: var(--rt-text-2);
  line-height: 1.8;
}

.terms-content h4 {
  margin: 20px 0 12px 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--rt-text);
}

.terms-content p {
  margin: 0 0 8px 0;
  text-indent: 2em;
}

.terms-content h4:first-child {
  margin-top: 0;
}

.agree-modal {
  max-width: 420px;
}

/* ---- 响应式：1024px 以下收起左栏，注册表单才是任务 ---- */

@media (max-width: 1024px) {
  .login-container {
    flex-direction: column;
  }

  .login-left {
    width: 100%;
    padding: 40px 32px;
    border-right: 0;
    border-bottom: 1px solid var(--rt-border);
    justify-content: flex-start;
  }

  .login-topbar {
    position: static;
    margin-bottom: 26px;
  }

  .brand-section {
    margin-bottom: 28px;
  }

  .logo-text h1 {
    font-size: 30px;
  }

  .fact-row {
    margin-top: 28px;
  }

  .feature-section {
    flex-direction: row;
    gap: 24px;
    flex-wrap: wrap;
  }

  .feature-item {
    flex: 1;
    min-width: 220px;
  }

  .login-right {
    padding: 40px 20px;
  }
}

@media (max-width: 480px) {
  .login-left {
    padding: 32px 20px;
  }
  .login-card {
    padding: 22px;
  }
  .logo-text h1 {
    font-size: 24px;
  }
  .feature-section {
    display: none;
  }
}
</style>
