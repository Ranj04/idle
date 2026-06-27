// https://docs.expo.dev/guides/using-eslint/
const expoConfig = require('eslint-config-expo/flat');

module.exports = [
  ...expoConfig,
  {
    rules: {
      // Web-React rules that don't apply to React Native <Text>.
      'react/no-unescaped-entities': 'off',
      'react/display-name': 'off',
    },
  },
  {
    ignores: ['node_modules/**', '.expo/**', 'dist/**'],
  },
];
