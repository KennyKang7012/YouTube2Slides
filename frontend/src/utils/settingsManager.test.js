/**
 * 「重置設定」曾漏清 Whisper 三欄（#6）。預設值集中在 getDefaultSettings()，
 * 這裡鎖住欄位存在，避免之後又只重置一半。
 */
import { getDefaultSettings } from './settingsManager';

describe('getDefaultSettings', () => {
  it('包含 Whisper 相關預設值', () => {
    expect(getDefaultSettings()).toMatchObject({
      useAiTranscription: false,
      whisperProvider: 'openai',
      whisperApiKey: '',
    });
  });

  it('包含 AI 翻譯與畫質預設值', () => {
    expect(getDefaultSettings()).toMatchObject({
      quality: '720',
      generateOutline: false,
      forceRetranslate: false,
      aiProvider: 'openai',
      apiKey: '',
    });
  });
});
