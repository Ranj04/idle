import { categoryEmoji, whenLabel } from './src/format';

it('maps categories to emoji with a fallback', () => {
  expect(categoryEmoji('coffee')).toBe('☕️');
  expect(categoryEmoji('unknown-thing')).toBe('✨');
});

it('labels a future end time as a relative string', () => {
  const inTwoHours = new Date(Date.now() + 2 * 60 * 60 * 1000).toISOString();
  expect(whenLabel(inTwoHours)).toMatch(/in \d+h/);
});
