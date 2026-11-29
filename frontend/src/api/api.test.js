/**
 * Ollama 模型清單的 URL 必須跟隨後端設定（#7：原本硬寫 localhost:8000）。
 */
const ORIGINAL = process.env.REACT_APP_API_URL;

const loadApi = () => {
  jest.resetModules();
  return require('./api');
};

afterEach(() => {
  if (ORIGINAL === undefined) {
    delete process.env.REACT_APP_API_URL;
  } else {
    process.env.REACT_APP_API_URL = ORIGINAL;
  }
});

describe('getOllamaModelsUrl', () => {
  it('未設定 REACT_APP_API_URL 時使用預設後端', () => {
    delete process.env.REACT_APP_API_URL;
    const { getOllamaModelsUrl } = loadApi();
    expect(getOllamaModelsUrl()).toBe('http://localhost:8000/api/ollama/models');
  });

  it('設定 REACT_APP_API_URL 時跟著更換', () => {
    process.env.REACT_APP_API_URL = 'https://backend.example.test';
    const { getOllamaModelsUrl } = loadApi();
    expect(getOllamaModelsUrl()).toBe(
      'https://backend.example.test/api/ollama/models'
    );
  });
});
