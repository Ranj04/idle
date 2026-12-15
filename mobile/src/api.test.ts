import { DEFAULT_API_BASE, resolveApiBase } from './api';

describe('resolveApiBase', () => {
  it('falls back to localhost when unset or blank', () => {
    expect(resolveApiBase(undefined)).toBe(DEFAULT_API_BASE);
    expect(resolveApiBase('  ')).toBe(DEFAULT_API_BASE);
  });

  it('uses the configured URL without trailing slashes', () => {
    expect(resolveApiBase('https://api.example.com/')).toBe('https://api.example.com');
    expect(resolveApiBase('http://192.168.1.20:8000')).toBe('http://192.168.1.20:8000');
  });
});
