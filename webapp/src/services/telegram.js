// Telegram WebApp Helper Service

const tg = window.Telegram?.WebApp;

export const telegram = {
  isAvailable: () => Boolean(tg),

  init() {
    if (tg) {
      tg.ready();
      tg.expand();
      tg.enableClosingConfirmation();
    }
  },

  getInitData() {
    return tg?.initData || '';
  },

  getUser() {
    return tg?.initDataUnsafe?.user || {
      id: 99999999,
      first_name: 'Foydalanuvchi',
      username: 'dev_user'
    };
  },

  // Haptic Feedback
  haptic: {
    impact(style = 'light') {
      try {
        tg?.HapticFeedback?.impactOccurred(style);
      } catch (e) {
        // ignore on desktop
      }
    },
    notification(type = 'success') {
      try {
        tg?.HapticFeedback?.notificationOccurred(type);
      } catch (e) {
        // ignore
      }
    },
    selection() {
      try {
        tg?.HapticFeedback?.selectionChanged();
      } catch (e) {
        // ignore
      }
    }
  },

  // BackButton
  backButton: {
    show(onClick) {
      if (tg?.BackButton) {
        tg.BackButton.show();
        if (onClick) {
          tg.BackButton.onClick(onClick);
        }
      }
    },
    hide(onClick) {
      if (tg?.BackButton) {
        tg.BackButton.hide();
        if (onClick) {
          tg.BackButton.offClick(onClick);
        }
      }
    }
  },

  close() {
    tg?.close();
  }
};
