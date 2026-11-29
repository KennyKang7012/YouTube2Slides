// CRA 會自動載入 src/setupTests.js，補上 jest-dom 的 matchers（toBeInTheDocument 等）。
import '@testing-library/jest-dom';

// jsdom 沒有實作 Element.scrollTo；SlideViewer 的縮圖自動置中會用到。
if (!Element.prototype.scrollTo) {
  Element.prototype.scrollTo = () => {};
}
