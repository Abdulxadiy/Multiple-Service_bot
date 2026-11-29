/** @type {import('tailwindcss').Config} */
const token = (name) => `rgb(var(--${name}) / <alpha-value>)`;

export default {
  content: ['./index.html', './src/**/*.{vue,js}'],
  // Tungi rejim <html class="dark"> orqali: Telegram'ning colorScheme qiymatiga qarab qo'yiladi
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        surface: token('bg'),
        card: token('card'),
        card2: token('card2'),
        ink: token('text'),
        hint: token('hint'),
        line: token('line'),
        acc: token('acc'),
        pos: token('green'),
        neg: token('red'),
        warn: token('amber')
      },
      borderRadius: {
        '4xl': '1.75rem'
      },
      boxShadow: {
        soft: '0 1px 2px rgb(15 23 42 / 0.04), 0 4px 16px rgb(15 23 42 / 0.04)',
        hero: '0 14px 30px -8px rgb(59 108 246 / 0.45)',
        sheet: '0 -10px 40px rgb(0 0 0 / 0.18)'
      },
      keyframes: {
        shimmer: { '100%': { transform: 'translateX(100%)' } },
        shake: {
          '10%, 90%': { transform: 'translateX(-1px)' },
          '20%, 80%': { transform: 'translateX(2px)' },
          '30%, 50%, 70%': { transform: 'translateX(-4px)' },
          '40%, 60%': { transform: 'translateX(4px)' }
        },
        pop: { '0%': { transform: 'scale(.6)', opacity: 0 }, '60%': { transform: 'scale(1.08)' }, '100%': { transform: 'scale(1)', opacity: 1 } }
      },
      animation: {
        shimmer: 'shimmer 1.4s infinite',
        shake: 'shake .45s cubic-bezier(.36,.07,.19,.97) both',
        pop: 'pop .35s cubic-bezier(.2,.9,.3,1.3) both'
      }
    }
  },
  plugins: []
};
