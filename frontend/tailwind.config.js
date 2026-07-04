/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./src/**/*.{js,jsx}"],
  theme: {
    colors: {
      white: 'white',
      'sanaGray': {
        100: '#F3F5F6',
        400: '#8A9EA8',
        600: '#4A626D',
        700: '#32454F',
        800: '#18232D',
        900: '#131D25',
      },
      'ring': { // colors of the cleaning rings
        100: '#F3F5F6', // = sanaGray-100
        200: '#5E65A3',
        300: '#015CD9',
        400: '#57A4ED',
      },
      'gray': {
        400: '#9CA3AF',
        500: '#6B7280',
        600: '#4B5563',
        700: '#374151',
        800: '#1F2937',
        900: '#111827',
      },
      'red': {
        500: '#EF4444',
      },
      'available': '#03B114',
      'reprocessingNeeded': '#FF6900',
      'errorLight': '#FFAA00',
      'errorDark': '#D89103',
    },
    extend: {},
  },
  plugins: [],
};
