// Telegram WebApp yordamchi xizmati

const tg = window.Telegram?.WebApp;
const inTelegram = Boolean(tg && tg.initData);

function versionAtLeast(v) {
  try {
    return Boolean(tg?.isVersionAtLeast?.(v));
  } catch (e) {
    return false;
  }
}

// Mavzu ranglari (style.css dagi --bg / --card bilan bir xil bo'lishi kerak)
const THEME_COLORS = {
  light: { bg: '#f2f4f8', card: '#ffffff' },
  dark: { bg: '#0b1220', card: '#141d2e' }
};

function currentScheme() {
  if (inTelegram && tg.colorScheme) return tg.colorScheme;
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

function applyTheme() {
  const scheme = currentScheme();
  document.documentElement.classList.toggle('dark', scheme === 'dark');
  const c = THEME_COLORS[scheme];
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', c.bg);
  if (!tg) return;
  try {
    if (versionAtLeast('6.1')) {
      tg.setHeaderColor(c.bg);
      tg.setBackgroundColor(c.bg);
    }
    if (versionAtLeast('7.10')) tg.setBottomBarColor(c.card);
  } catch (e) {
    // eski mijozlar
  }
}

// ---- MainButton: Telegram'ning pastdagi katta tugmasi ----
let mainHandler = null;

const mainButton = {
  // Telegram ichida bo'lsa true: forma o'z tugmasini chizmaydi
  get supported() {
    return inTelegram && Boolean(tg.MainButton);
  },
  show({ text, onClick, disabled = false, loading = false, color }) {
    if (!this.supported) return;
    const mb = tg.MainButton;
    if (mainHandler) mb.offClick(mainHandler);
    mainHandler = onClick;
    mb.onClick(mainHandler);
    const params = { text, is_visible: true, is_active: !disabled };
    if (color) params.color = color;
    else params.color = document.documentElement.classList.contains('dark') ? '#5b8cff' : '#3b6cf6';
    params.text_color = '#ffffff';
    mb.setParams(params);
    if (loading) mb.showProgress(false);
    else mb.hideProgress();
  },
  update({ text, disabled, loading }) {
    if (!this.supported || !mainHandler) return;
    const mb = tg.MainButton;
    const params = {};
    if (text !== undefined) params.text = text;
    if (disabled !== undefined) params.is_active = !disabled;
    mb.setParams(params);
    if (loading) mb.showProgress(false);
    else mb.hideProgress();
  },
  hide() {
    if (!this.supported) return;
    const mb = tg.MainButton;
    if (mainHandler) mb.offClick(mainHandler);
    mainHandler = null;
    mb.hideProgress();
    mb.hide();
  }
};

// ---- BackButton ----
let backHandler = null;

export const telegram = {
  inTelegram,
  isAvailable: () => Boolean(tg),

  init() {
    applyTheme();
    if (tg) {
      tg.ready();
      tg.expand();
      try {
        tg.enableClosingConfirmation();
      } catch (e) {}
      // Pastga surganda Mini App yopilib qolmasin (bottom sheet va ro'yxatlar uchun)
      if (versionAtLeast('7.7')) {
        try {
          tg.disableVerticalSwipes();
        } catch (e) {}
      }
      tg.onEvent?.('themeChanged', applyTheme);
    } else {
      window.matchMedia?.('(prefers-color-scheme: dark)').addEventListener?.('change', applyTheme);
    }
  },

  getInitData() {
    return tg?.initData || '';
  },

  getUser() {
    return (
      tg?.initDataUnsafe?.user || {
        id: 99999999,
        first_name: 'Foydalanuvchi',
        username: 'dev_user'
      }
    );
  },

  haptic: {
    impact(style = 'light') {
      try {
        tg?.HapticFeedback?.impactOccurred(style);
      } catch (e) {}
    },
    notification(type = 'success') {
      try {
        tg?.HapticFeedback?.notificationOccurred(type);
      } catch (e) {}
    },
    selection() {
      try {
        tg?.HapticFeedback?.selectionChanged();
      } catch (e) {}
    }
  },

  // Bitta umumiy BackButton ishlovchisi: App qaysi amal bajarilishini o'zi hal qiladi
  backButton: {
    set(onClick) {
      if (!tg?.BackButton) return;
      if (backHandler) tg.BackButton.offClick(backHandler);
      backHandler = onClick || null;
      if (backHandler) {
        tg.BackButton.onClick(backHandler);
        tg.BackButton.show();
      } else {
        tg.BackButton.hide();
      }
    }
  },

  mainButton,

  // Tasdiqlash oynasi: Telegram'ning o'z oynasi, bo'lmasa brauzerniki
  confirm(message) {
    return new Promise((resolve) => {
      if (inTelegram && versionAtLeast('6.2') && tg.showConfirm) {
        try {
          tg.showConfirm(message, (ok) => resolve(Boolean(ok)));
          return;
        } catch (e) {}
      }
      resolve(window.confirm(message));
    });
  },

  openTelegramLink(url) {
    if (tg?.openTelegramLink) tg.openTelegramLink(url);
    else window.open(url, '_blank');
  },

  close() {
    tg?.close();
  }
};
