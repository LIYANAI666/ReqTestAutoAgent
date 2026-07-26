<script setup lang="ts">import { ref, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import { useUserStore } from '@/stores/user';
import { icons } from '@/icons';
import { ElMessage } from 'element-plus';
import { getCaptcha, verifyCaptcha } from '@/utils/captcha';
import type { LoginType } from '@/stores/user';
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
 { value: 'username', label: '账号密码登录' },
 { value: 'phone', label: '手机验证码登录' }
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
 return '请输入用户名';
 if (value.length < 4)
 return '用户名长度不能少于 4 位';
 if (value.length > 32)
 return '用户名长度不能超过 32 位';
 if (!/^[a-zA-Z0-9_-]+$/.test(value))
 return '用户名只能包含字母、数字、下划线和短横杠';
 if (/^\d+$/.test(value))
 return '用户名不能纯数字';
 if (/^[a-zA-Z]+$/.test(value) && value.length < 6)
 // TEMP_DEV: allow admin user for testing
 return value === 'admin' ? '' : '用户名不能纯字母（至少 6 位）';
 const sensitiveWords = ['root', 'super', 'test', 'guest', 'system', 'master', 'owner', 'null', 'undefined', 'anonymous', 'user', 'demo', 'temp', 'default'];
 // TEMP_DEV: 'admin' removed from sensitive words for testing
 if (sensitiveWords.includes(value.toLowerCase()))
 return `用户名不能使用敏感词：${value}`;
 const keywords = ['select', 'insert', 'update', 'delete', 'drop', 'create', 'alter', 'truncate', 'union', 'exec', 'script'];
 if (keywords.some(k => value.toLowerCase().includes(k)))
 return '用户名不能包含系统关键字';
 if (value.startsWith('_') || value.startsWith('-'))
 return '用户名不能以下划线或短横杠开头';
 if (value.endsWith('_') || value.endsWith('-'))
 return '用户名不能以下划线或短横杠结尾';
 if (value.includes('__') || value.includes('--'))
 return '用户名不能包含连续的下划线或短横杠';
 return '';
}
function validateLoginPhone(): string {
 const value = loginForm.value.username.trim();
 if (!value)
 return '请输入手机号';
 if (!/^1[3-9]\d{9}$/.test(value))
 return '请输入正确的11位手机号';
 return '';
}
function validateLoginPassword(): string {
 const value = loginForm.value.password;
 if (!value)
 return '请输入密码';
 // TEMP_DEV: simplified for testing
 if (value.length < 6)
 return '密码长度不能少于 6 位';
 return '';
}
function validateLoginCaptcha(): string {
 if (!loginForm.value.captcha)
 return '请输入验证码';
 if (!verifyCaptcha(loginForm.value.captcha))
 return '验证码错误';
 return '';
}
function validateLoginSmsCode(): string {
 if (!loginForm.value.smsCode)
 return '请输入验证码';
 if (!/^\d{4,6}$/.test(loginForm.value.smsCode))
 return '请输入正确的验证码格式';
 return '';
}
// ========== 注册验证函数 ==========
function validateRegisterPhone(): string {
 const value = registerForm.value.phone.trim();
 if (!value)
 return '请输入手机号';
 if (!/^1[3-9]\d{9}$/.test(value))
 return '请输入正确的11位手机号';
 return '';
}
function validateRegisterImageCaptcha(): string {
 if (!registerForm.value.imageCaptcha)
 return '请输入图形验证码';
 return '';
}
function validateRegisterSmsCode(): string {
 if (!registerForm.value.smsCode)
 return '请输入短信验证码';
 if (!/^\d{6}$/.test(registerForm.value.smsCode))
 return '请输入正确的6位验证码';
 return '';
}
function validateRegisterPassword(): string {
 const value = registerForm.value.password;
 if (!value)
 return '请输入密码';
 if (value.length < 8)
 return '密码长度不能少于 8 位';
 if (value.length > 20)
 return '密码长度不能超过 20 位';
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
 return '密码必须包含大写字母、小写字母和数字';
 const weakPasswords = ['123456', '12345678', 'password', 'qwerty', 'abc123', '111111', '123123', 'admin', 'root', 'test', '123456789', '000000'];
 if (weakPasswords.includes(value.toLowerCase()))
 return '密码过于简单，请使用更复杂的密码';
 return '';
}
function validateRegisterConfirmPassword(): string {
 if (!registerForm.value.confirmPassword)
 return '请确认密码';
 if (registerForm.value.confirmPassword !== registerForm.value.password)
 return '两次输入的密码不一致';
 return '';
}
// ========== 邮箱注册验证函数 ==========
function validateEmailRegisterEmail(): string {
  const value = registerForm.value.emailRegisterEmail.trim();
  if (!value) return '请输入邮箱';
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) return '请输入正确的邮箱格式';
  return '';
}
function validateEmailRegisterPassword(): string {
  const value = registerForm.value.password;
  if (!value) return '请输入密码';
  if (value.length < 8) return '密码长度不能少于 8 位';
  if (value.length > 20) return '密码长度不能超过 20 位';
  let hasUpper = false, hasLower = false, hasNumber = false;
  for (const char of value) {
    if (char >= 'A' && char <= 'Z') hasUpper = true;
    else if (char >= 'a' && char <= 'z') hasLower = true;
    else if (char >= '0' && char <= '9') hasNumber = true;
  }
  if (!hasUpper || !hasLower || !hasNumber) return '密码必须包含大写字母、小写字母和数字';
  return '';
}
function validateEmailRegisterConfirmPassword(): string {
  if (!registerForm.value.confirmPassword) return '请确认密码';
  if (registerForm.value.confirmPassword !== registerForm.value.password) return '两次输入的密码不一致';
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
 catch (error) {
 ElMessage.error('发送失败，请稍后重试');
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
 catch (error) {
 ElMessage.error('发送失败，请稍后重试');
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
      ElMessage.success('登录成功');
      if (rememberMe.value) {
        localStorage.setItem('remember_me', 'true');
      }
      router.push('/dashboard');
    }
    else {
      if (result.needRegister) {
        ElMessage.warning(result.message || '用户未注册，请先注册');
        setTimeout(() => {
          currentView.value = 'register';
        }, 1500);
      } else {
        ElMessage.error(result.message || '登录失败');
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
        ElMessage.success('注册成功！正在为您登录...');
        const loginResult = await userStore.loginByUsername(
          registerForm.value.emailRegisterUsername || registerForm.value.emailRegisterEmail.split('@')[0],
          registerForm.value.password
        );
        if (loginResult.success) {
          setTimeout(() => { router.push('/dashboard'); }, 500);
        } else {
          ElMessage.warning('自动登录失败，请手动登录');
          switchView('login');
        }
      } else {
        if (data.need_login) {
          ElMessage.warning(data.message || '该账号已被注册，请直接登录');
          setTimeout(() => { currentView.value = 'login'; }, 1500);
        } else {
          ElMessage.error(data.message || data.detail || '注册失败');
        }
      }
    } catch (error: any) {
      console.error('注册失败:', error);
      ElMessage.error(error?.response?.data?.message || error?.message || '注册失败，请稍后重试');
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
        ElMessage.success('注册成功！正在为您登录...');
        // 自动登录 - 使用手机号作为用户名
        const loginResult = await userStore.loginByUsername(registerForm.value.phone, registerForm.value.password);
        if (loginResult.success) {
          setTimeout(() => {
            router.push('/dashboard');
          }, 500);
        } else {
          ElMessage.warning('自动登录失败，请手动登录');
          switchView('login');
        }
      } else {
        if (data.need_login) {
          ElMessage.warning(data.message || '该账号已被注册，请直接登录');
          setTimeout(() => {
            currentView.value = 'login';
          }, 1500);
        } else {
          ElMessage.error(data.message || '注册失败');
        }
      }
    } else {
      const errorMessage = data.message || data.detail || `注册失败（状态码：${response.status}）`;
      if (data.need_login) {
        ElMessage.warning(errorMessage || '该账号已被注册，请直接登录');
        setTimeout(() => {
          currentView.value = 'login';
        }, 1500);
      } else {
        ElMessage.error(errorMessage);
      }
    }
  } catch (error: any) {
    console.error('注册失败:', error);
    const errorMsg = error?.response?.data?.message || error?.response?.data?.detail || error?.message || '注册失败，请稍后重试';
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
      <div class="brand-section">
        <div class="logo-text">
          <h1>测试用例智能生成Agent</h1>
          <p>AI驱动的智能测试用例生成平台</p>
        </div>
      </div>
      <div class="feature-section">
        <div class="feature-item">
          <div class="feature-icon blue">
            <component :is="icons.Wand2Icon" class="w-6 h-6" />
          </div>
          <div class="feature-content">
            <h3>智能生成</h3>
            <p>基于AI技术自动生成高质量测试用例</p>
          </div>
        </div>
        <div class="feature-item">
          <div class="feature-icon green">
            <component :is="icons.CheckCircleIcon" class="w-6 h-6" />
          </div>
          <div class="feature-content">
            <h3>覆盖全面</h3>
            <p>支持多种测试类型</p>
          </div>
        </div>
        <div class="feature-item">
          <div class="feature-icon purple">
            <component :is="icons.TrendingUpIcon" class="w-6 h-6" />
          </div>
          <div class="feature-content">
            <h3>效率提升</h3>
            <p>大幅提升测试用例编写效率</p>
          </div>
        </div>
      </div>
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
              登录
            </button>
            <button 
              class="tab-btn" 
              :class="{ active: currentView === 'register' }"
              @click="switchView('register')"
            >
              注册
            </button>
          </div>
          
          <!-- 登录表单 -->
          <template v-if="currentView === 'login'">
            <div class="card-header">
              <h2 class="card-title">欢迎回来</h2>
              <p class="card-subtitle">请登录您的账户</p>
            </div>
            
            <form @submit.prevent="handleLogin" class="login-form">
              <!-- 用户名/手机号输入 -->
              <div class="form-group">
                <div class="input-wrapper">
                  <input 
                    v-model="loginForm.username" 
                    type="text" 
                    :placeholder="loginType === 'phone' ? '请输入手机号' : '请输入用户名'" 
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
                    placeholder="请输入密码" 
                    class="form-input password-input" 
                    :class="{ 'error': loginErrors.password }"
                    @blur="onLoginPasswordBlur"
                  />
                  <button type="button" class="pwd-toggle-btn" @click="showLoginPwd = !showLoginPwd" :title="showLoginPwd ? '隐藏密码' : '显示密码'">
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
                      placeholder="请输入验证码" 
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
                      {{ loginSmsCountdown > 0 ? `${loginSmsCountdown}s` : '获取验证码' }}
                    </button>
                  </template>
                  <template v-else>
                    <input 
                      v-model="loginForm.captcha" 
                      type="text" 
                      placeholder="请输入验证码" 
                      class="form-input captcha-input" 
                      :class="{ 'error': loginErrors.captcha }"
                      @blur="onLoginCaptchaBlur"
                    />
                    <div class="captcha-box" @click="refreshLoginCaptcha">
                      <img :src="loginCaptchaImage" alt="验证码" class="captcha-img" />
                    </div>
                  </template>
                </div>
                <span v-if="loginErrors.captcha || loginErrors.smsCode" class="error-message">
                  {{ loginErrors.captcha || loginErrors.smsCode }}
                </span>
              </div>
              
              <!-- 登录方式切换链接 -->
              <div class="login-type-switch">
                <span class="switch-hint">其他登录方式：</span>
                <a 
                  v-for="option in loginOptions.filter(o => o.value !== loginType)" 
                  :key="option.value"
                  href="javascript:void(0)" 
                  class="switch-link"
                  @click="switchLoginType(option.value as LoginType)"
                >
                  {{ option.label }}
                </a>
              </div>
              
              <!-- 记住我 & 忘记密码 -->
              <div class="login-extra">
                <label class="remember-me">
                  <input v-model="rememberMe" type="checkbox" class="remember-checkbox" />
                  <span class="remember-text">记住我</span>
                </label>
                <a href="javascript:void(0)" class="forgot-pwd-link" @click="ElMessage.info('请联系管理员重置密码')">忘记密码？</a>
              </div>
              
              <button type="submit" class="login-btn" :disabled="loading">
                <span v-if="!loading">登 录</span>
                <span v-else class="loading-state">
                  <span class="loading-spinner"></span>
                  登录中...
                </span>
              </button>
            </form>
          </template>
          
          <!-- 注册表单 -->
          <template v-else>
            <div class="card-header">
              <h2 class="card-title">创建账户</h2>
              <p class="card-subtitle">请填写注册信息</p>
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
                  手机号注册
                </button>
                <button 
                  type="button" 
                  class="register-mode-btn" 
                  :class="{ active: registerMode === 'email' }"
                  @click="switchRegisterMode('email')"
                >
                  邮箱注册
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
                      placeholder="请输入邮箱" 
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
                      placeholder="设置用户名（可选，不填则使用邮箱前缀）" 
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
                      placeholder="设置昵称（可选）" 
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
                      placeholder="请输入密码（8-20位，包含大小写字母和数字）" 
                      class="form-input"
                    />
                    <button type="button" class="pwd-toggle-btn" @click="showRegisterPwd = !showRegisterPwd" :title="showRegisterPwd ? '隐藏密码' : '显示密码'">
                      <component :is="showRegisterPwd ? icons.EyeOffIcon : icons.EyeIcon" class="pwd-toggle-icon" />
                    </button>
                  </div>
                  <div v-if="registerForm.password" class="pwd-strength">
                    <div class="pwd-strength-bar">
                      <div class="pwd-strength-fill" :class="'pwd-strength-' + registerPwdStrength" :style="{ width: (registerPwdStrength / 4 * 100) + '%' }"></div>
                    </div>
                    <span class="pwd-strength-text" v-if="registerPwdStrength === 0">弱</span>
                    <span class="pwd-strength-text" v-else-if="registerPwdStrength <= 2">一般</span>
                    <span class="pwd-strength-text" v-else-if="registerPwdStrength === 3">强</span>
                    <span class="pwd-strength-text" v-else>非常强</span>
                  </div>
                </div>
                <!-- 确认密码 -->
                <div class="form-group">
                  <div class="input-wrapper pwd-wrapper">
                    <input 
                      v-model="registerForm.confirmPassword" 
                      :type="showRegisterConfirmPwd ? 'text' : 'password'" 
                      placeholder="请确认密码" 
                      class="form-input"
                    />
                    <button type="button" class="pwd-toggle-btn" @click="showRegisterConfirmPwd = !showRegisterConfirmPwd" :title="showRegisterConfirmPwd ? '隐藏密码' : '显示密码'">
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
                    placeholder="请输入手机号" 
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
                    placeholder="请输入验证码" 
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
                    {{ registerSmsCountdown > 0 ? `${registerSmsCountdown}s` : '获取验证码' }}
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
                    placeholder="请输入图形验证码" 
                    class="form-input captcha-input" 
                    :class="{ 'error': registerErrors.imageCaptcha }"
                    maxlength="4"
                    @blur="onRegisterImageCaptchaBlur"
                  />
                  <div class="captcha-box" @click="refreshRegisterCaptcha">
                    <img v-if="registerCaptchaImage" :src="registerCaptchaImage" alt="验证码" class="captcha-img" />
                    <span v-else class="captcha-placeholder">点击获取</span>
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
                    placeholder="设置密码（8-20位，包含大小写字母和数字）" 
                    class="form-input" 
                    :class="{ 'error': registerErrors.password }"
                    @blur="onRegisterPasswordBlur"
                  />
                  <button type="button" class="pwd-toggle-btn" @click="showRegisterPwd = !showRegisterPwd" :title="showRegisterPwd ? '隐藏密码' : '显示密码'">
                    <component :is="showRegisterPwd ? icons.EyeOffIcon : icons.EyeIcon" class="pwd-toggle-icon" />
                  </button>
                </div>
                <span v-if="registerErrors.password" class="error-message">{{ registerErrors.password }}</span>
                <div v-if="registerForm.password" class="pwd-strength">
                  <div class="pwd-strength-bar">
                    <div class="pwd-strength-fill" :class="'pwd-strength-' + registerPwdStrength" :style="{ width: (registerPwdStrength / 4 * 100) + '%' }"></div>
                  </div>
                  <span class="pwd-strength-text" v-if="registerPwdStrength === 0">弱</span>
                  <span class="pwd-strength-text" v-else-if="registerPwdStrength <= 2">一般</span>
                  <span class="pwd-strength-text" v-else-if="registerPwdStrength === 3">强</span>
                  <span class="pwd-strength-text" v-else>非常强</span>
                </div>
              </div>
              
              <!-- 确认密码 -->
              <div class="form-group">
                <div class="input-wrapper pwd-wrapper">
                  <input 
                    v-model="registerForm.confirmPassword" 
                    :type="showRegisterConfirmPwd ? 'text' : 'password'" 
                    placeholder="请确认密码" 
                    class="form-input" 
                    :class="{ 'error': registerErrors.confirmPassword }"
                    @blur="onRegisterConfirmPasswordBlur"
                  />
                  <button type="button" class="pwd-toggle-btn" @click="showRegisterConfirmPwd = !showRegisterConfirmPwd" :title="showRegisterConfirmPwd ? '隐藏密码' : '显示密码'">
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
                    我已阅读并同意
                    <a href="#" class="terms-link" @click.prevent="openTermsModal">用户服务协议</a>
                    和
                    <a href="#" class="terms-link" @click.prevent="openPrivacyModal">隐私政策</a>
                  </span>
                </label>
                <span v-if="registerErrors.agreeTerms" class="error-message terms-error">{{ registerErrors.agreeTerms }}</span>
              </div>
              
              <button type="submit" class="register-btn" :disabled="loading">
                <span v-if="!loading">注 册</span>
                <span v-else class="loading-state">
                  <span class="loading-spinner"></span>
                  注册中...
                </span>
              </button>
              
              <!-- 已有账号引导 -->
              <div class="login-switch-hint">
                <span>已有账号？</span>
                <a href="javascript:void(0)" @click="switchView('login')">去登录</a>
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
          <h3>提示</h3>
        </div>
        <div class="modal-body">
          <p>请先阅读并同意 <a href="#" @click.prevent="openTermsModal" class="link">用户服务协议</a> 和 <a href="#" @click.prevent="openPrivacyModal" class="link">隐私政策</a></p>
          <p>请问您是否同意上述协议？</p>
        </div>
        <div class="modal-footer">
          <button class="modal-btn cancel-btn" @click="handleAgreeModalCancel">否</button>
          <button class="modal-btn confirm-btn" @click="handleAgreeModalConfirm">是</button>
        </div>
      </div>
    </div>
    
    <!-- 用户服务协议弹窗 -->
    <div v-if="showTermsModal || showPrivacyModal" class="modal-overlay" @click.self="closeTermsModal">
      <div class="modal-content terms-modal">
        <div class="modal-header">
          <h3>{{ activeModalTab === 'terms' ? '用户服务协议' : '隐私政策' }}</h3>
          <button class="close-btn" @click="closeTermsModal">×</button>
        </div>
        <div class="modal-body terms-body">
          <div v-if="activeModalTab === 'terms'" class="terms-content">
            <h4>一、服务条款</h4>
            <p>欢迎您使用本服务。在使用本服务前，请您仔细阅读以下条款。</p>
            
            <h4>二、用户账号</h4>
            <p>1. 用户需注册账号后才能使用本服务。</p>
            <p>2. 用户应妥善保管账号和密码，不得转借他人使用。</p>
            <p>3. 如发现账号异常，应及时联系客服处理。</p>
            
            <h4>三、用户义务</h4>
            <p>1. 用户应遵守国家法律法规和本服务条款。</p>
            <p>2. 用户不得利用本服务进行违法活动。</p>
            <p>3. 用户应保证提供的信息真实有效。</p>
            
            <h4>四、服务变更</h4>
            <p>本公司有权根据业务发展需要变更服务内容，变更前将提前通知用户。</p>
            
            <h4>五、免责声明</h4>
            <p>本公司对因不可抗力导致的服务中断不承担责任。</p>
            
            <h4>六、条款修改</h4>
            <p>本公司有权修改本条款，修改后将在网站公告。</p>
          </div>
          
          <div v-else class="terms-content">
            <h4>一、隐私保护</h4>
            <p>我们重视您的隐私保护，承诺严格遵守相关法律法规。</p>
            
            <h4>二、信息收集</h4>
            <p>1. 注册时收集的信息：手机号、用户名、邮箱等。</p>
            <p>2. 使用过程中收集的信息：IP地址、使用记录等。</p>
            <p>3. 信息用途：提供服务、安全保障、改进产品。</p>
            
            <h4>三、信息保护</h4>
            <p>1. 采用加密技术保护数据传输。</p>
            <p>2. 限制内部人员访问权限。</p>
            <p>3. 定期进行安全审计。</p>
            
            <h4>四、信息共享</h4>
            <p>1. 不会向第三方出售用户信息。</p>
            <p>2. 依法配合司法机关调查。</p>
            <p>3. 经用户同意的情况下可共享信息。</p>
            
            <h4>五、用户权利</h4>
            <p>1. 用户可查询、修改个人信息。</p>
            <p>2. 用户可申请注销账号。</p>
            <p>3. 用户可选择退出某些数据收集。</p>
            
            <h4>六、政策变更</h4>
            <p>本政策可能会不定期更新，更新后将在网站公告。</p>
          </div>
        </div>
        <div class="modal-footer">
          <button class="modal-btn confirm-btn" @click="closeTermsModal">我已阅读</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.login-container {
  display: flex;
  height: 100vh;
  min-height: 600px;
  width: 100%;
  overflow: hidden;
}
.login-left {
  width: 35%;
  background: linear-gradient(135deg, #1a2d47 0%, #2B4870 40%, #1E3454 100%);
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  padding-top: 132px;
  padding-left: 70px;
  padding-right: 20px;
  padding-bottom: 30px;
  color: white;
  overflow: hidden;
  text-shadow: 0 1px 3px rgba(0, 0, 0, 0.3);
}

.brand-section {
  position: relative;
  z-index: 1;
  margin-bottom: 72px;
}
.logo-text h1 {
  font-size: 31px;
  font-weight: 700;
  margin: 0;
  letter-spacing: 2px;
}
.logo-text p {
  font-size: 17px;
  margin: 4px 0 0;
  opacity: 0.85;
}
.feature-section {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  gap: 36px;
}
.feature-item {
  display: flex;
  align-items: center;
  gap: 22px;
}
.feature-icon {
  width: 50px;
  height: 50px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  border: 1px solid rgba(255, 255, 255, 0.2);
}
.feature-icon.blue { 
  background: rgba(43, 72, 112, 0.35); 
  box-shadow: 0 4px 16px rgba(43, 72, 112, 0.2);
}
.feature-icon.green { 
  background: rgba(43, 72, 112, 0.25); 
  box-shadow: 0 4px 16px rgba(43, 72, 112, 0.15);
}
.feature-icon.purple { 
  background: rgba(43, 72, 112, 0.3); 
  box-shadow: 0 4px 16px rgba(43, 72, 112, 0.18);
}
.feature-content h3 {
  font-size: 19px;
  font-weight: 600;
  margin: 0 0 4px;
}
.feature-content p {
  font-size: 15px;
  margin: 0;
  opacity: 0.85;
}
.login-right {
  width: 65%;
  background: #ffffff;
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding: 30px;
  padding-top: 40px;
}
.login-card-wrapper {
  width: 100%;
  max-width: 400px;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.login-card {
  width: 100%;
  background: rgba(255, 255, 255, 0.9);
  border-radius: 14px;
  padding: 30px;
  box-shadow: 0 6px 24px rgba(0, 0, 0, 0.08), 
              inset 0 0 0 1px rgba(255, 255, 255, 0.8),
              inset 0 0 20px rgba(255, 255, 255, 0.4);
  border: 2px solid rgba(255, 255, 255, 0.6);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
}

/* 标签切换 */
.tab-container {
  display: flex;
  margin-bottom: 24px;
  background: rgba(0, 0, 0, 0.05);
  border-radius: 12px;
  padding: 4px;
}
.tab-btn {
  flex: 1;
  padding: 12px 20px;
  background: transparent;
  border: none;
  border-radius: 10px;
  color: #64748b;
  font-size: 15px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}
.tab-btn.active {
  background: white;
  color: #2B4870;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
}
.tab-btn:hover:not(.active) {
  color: #1e293b;
}

.card-header {
  text-align: center;
  margin-bottom: 24px;
}
.card-title {
  font-size: 24px;
  font-weight: 600;
  color: #1e293b;
  margin: 0 0 8px;
}
.card-subtitle {
  font-size: 14px;
  color: #64748b;
  margin: 0;
}

.login-form, .register-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.input-wrapper {
  position: relative;
  display: flex;
  align-items: center;
}
.form-input {
  width: 100%;
  padding: 12px 14px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  color: #1e293b;
  font-size: 13px;
  outline: none;
  transition: all 0.2s ease;
}
.form-input::placeholder { color: #94a3b8; }
.form-input:focus {
  border-color: #2B4870;
  box-shadow: 0 0 0 3px rgba(43,72,112,0.1);
}
.form-input.error {
  border-color: #ef4444;
}
.form-input.error:focus {
  border-color: #ef4444;
  box-shadow: 0 0 0 3px rgba(239,68,68,0.1);
}
.error-message {
  display: block;
  color: #ef4444;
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
  border-radius: 10px;
  overflow: hidden;
  cursor: pointer;
  border: 1px solid #e2e8f0;
  background: #f8fafc;
  display: flex;
  align-items: center;
  justify-content: center;
}
.captcha-box:hover { border-color: #2B4870; }
.captcha-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.captcha-placeholder {
  font-size: 12px;
  color: #94a3b8;
}
.send-code-btn {
  padding: 10px 18px;
  background: linear-gradient(135deg, #2B4870, #1E3454);
  border: none;
  border-radius: 10px;
  color: white;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
  white-space: nowrap;
}
.send-code-btn:hover:not(:disabled) {
  background: linear-gradient(135deg, #3A5A8C, #2B4870);
}
.send-code-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

/* 密码可见性切换 */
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
  color: #94a3b8;
  transition: color 0.2s;
  z-index: 1;
}
.pwd-toggle-btn:hover {
  color: #2B4870;
}
.pwd-toggle-icon {
  width: 18px;
  height: 18px;
}

/* 密码强度指示器 */
.pwd-strength {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
}
.pwd-strength-bar {
  flex: 1;
  height: 4px;
  background: #e2e8f0;
  border-radius: 2px;
  overflow: hidden;
}
.pwd-strength-fill {
  height: 100%;
  border-radius: 2px;
  transition: width 0.3s ease, background 0.3s ease;
}
.pwd-strength-0 { background: #ef4444; }
.pwd-strength-1 { background: #f59e0b; }
.pwd-strength-2 { background: #f59e0b; }
.pwd-strength-3 { background: #10b981; }
.pwd-strength-4 { background: #059669; }
.pwd-strength-text {
  font-size: 11px;
  color: #8896A7;
  white-space: nowrap;
}

/* 账号类型选择器 */
.account-type-selector {
  display: flex;
  gap: 8px;
}
.account-type-btn {
  flex: 1;
  padding: 10px 16px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  color: #64748b;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}
.account-type-btn.active {
  background: rgba(43, 72, 112, 0.1);
  border-color: #2B4870;
  color: #2B4870;
}
.account-type-btn:hover:not(.active) {
  border-color: #cbd5e1;
}

/* 注册模式选择器 */
.register-mode-selector {
  display: flex;
  gap: 8px;
  margin-bottom: 20px;
}
.register-mode-btn {
  flex: 1;
  padding: 10px 16px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  color: #64748b;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}
.register-mode-btn.active {
  background: rgba(43, 72, 112, 0.1);
  border-color: #2B4870;
  color: #2B4870;
}
.register-mode-btn:hover:not(.active) {
  border-color: #cbd5e1;
}

.login-btn {
  margin-top: 8px;
  padding: 14px;
  background: linear-gradient(135deg, #2B4870, #1E3454);
  border: none;
  border-radius: 10px;
  color: white;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
}
.login-btn:hover:not(:disabled) {
  background: linear-gradient(135deg, #3A5A8C, #2B4870);
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(43, 72, 112, 0.3);
}
.login-btn:disabled {
  opacity: 0.7;
  cursor: not-allowed;
}

.register-btn {
  margin-top: 12px;
  padding: 13px;
  background: linear-gradient(135deg, #2B4870, #1E3454);
  border: none;
  border-radius: 10px;
  color: white;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
  box-shadow: 0 3px 12px rgba(43, 72, 112, 0.3);
}
.register-btn:hover:not(:disabled) {
  background: linear-gradient(135deg, #3A5A8C, #2B4870);
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(43, 72, 112, 0.4);
}
.register-btn:active:not(:disabled) {
  transform: translateY(0);
}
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
  border: 2px solid rgba(255,255,255,0.3);
  border-top-color: white;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }

/* 登录方式切换 */
.login-type-switch {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid #e2e8f0;
}
.switch-hint {
  font-size: 12px;
  color: #94a3b8;
}
.switch-link {
  font-size: 12px;
  color: #2B4870;
  text-decoration: none;
  transition: color 0.2s ease;
}
.switch-link:hover {
  color: #1E3454;
  text-decoration: underline;
}

/* 记住我 & 忘记密码 */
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
  accent-color: #2B4870;
  cursor: pointer;
}
.remember-text {
  font-size: 12px;
  color: #64748b;
  user-select: none;
}
.forgot-pwd-link {
  font-size: 12px;
  color: #2B4870;
  text-decoration: none;
  transition: color 0.2s;
}
.forgot-pwd-link:hover {
  color: #1E3454;
  text-decoration: underline;
}

/* 注册页底部引导 */
.login-switch-hint {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  margin-top: 12px;
  padding-top: 14px;
  border-top: 1px solid #e2e8f0;
  font-size: 13px;
  color: #64748b;
}
.login-switch-hint a {
  color: #2B4870;
  text-decoration: none;
  font-weight: 500;
  transition: color 0.2s;
}
.login-switch-hint a:hover {
  color: #1E3454;
  text-decoration: underline;
}

/* 协议勾选 */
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
  accent-color: #2B4870;
}
.terms-text {
  font-size: 12px;
  color: #64748b;
  line-height: 1.5;
}
.terms-link {
  color: #2B4870;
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
  color: #94a3b8;
  margin: 0;
}
.copyright {
  margin-top: 28px;
  font-size: 12px;
  color: #94a3b8;
}

/* 弹窗样式 */
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.modal-content {
  background: white;
  border-radius: 12px;
  box-shadow: 0 20px 40px rgba(0, 0, 0, 0.2);
  max-width: 480px;
  width: 90%;
  overflow: hidden;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 18px 24px;
  border-bottom: 1px solid #e2e8f0;
  background: #f8fafc;
}

.modal-header h3 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: #1e293b;
}

.close-btn {
  width: 28px;
  height: 28px;
  border: none;
  background: transparent;
  font-size: 24px;
  color: #94a3b8;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
}

.close-btn:hover {
  color: #64748b;
}

.modal-body {
  padding: 24px;
}

.modal-body p {
  margin: 0 0 12px 0;
  font-size: 14px;
  color: #475569;
  line-height: 1.6;
}

.modal-body .link {
  color: #2B4870;
  text-decoration: none;
}
.modal-body .link:hover {
  text-decoration: underline;
}

.modal-footer {
  display: flex;
  gap: 12px;
  padding: 16px 24px;
  border-top: 1px solid #e2e8f0;
  justify-content: flex-end;
}

.modal-btn {
  padding: 10px 24px;
  border: none;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}

.modal-btn.cancel-btn {
  background: #f1f5f9;
  color: #64748b;
}

.modal-btn.cancel-btn:hover {
  background: #e2e8f0;
}

.modal-btn.confirm-btn {
  background: linear-gradient(135deg, #2B4870, #1E3454);
  color: white;
}
.modal-btn.confirm-btn:hover {
  background: linear-gradient(135deg, #3A5A8C, #2B4870);
}

/* 协议弹窗特殊样式 */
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
  color: #475569;
  line-height: 1.8;
}

.terms-content h4 {
  margin: 20px 0 12px 0;
  font-size: 14px;
  font-weight: 600;
  color: #1e293b;
}

.terms-content p {
  margin: 0 0 8px 0;
  text-indent: 2em;
}

.terms-content h4:first-child {
  margin-top: 0;
}

/* 同意弹窗特殊样式 */
.agree-modal {
  max-width: 420px;
}

@media (max-width: 900px) {
  .login-container {
    flex-direction: column;
    height: auto;
    min-height: 100vh;
  }
  .login-left {
    width: 100%;
    padding: 40px;
    min-height: 300px;
  }
  .login-right {
    width: 100%;
    padding: 40px 20px;
  }
  .feature-section {
    display: flex;
    gap: 24px;
    flex-wrap: wrap;
  }
  .feature-item {
    flex: 1;
    min-width: 180px;
    margin-bottom: 0;
  }
}
@media (max-width: 480px) {
  .login-left { padding: 30px 20px; }
  .login-card { padding: 24px; }
  .logo-text h1 { font-size: 24px; }
}
</style>