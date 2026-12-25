import localFont from "next/font/local";

// Be Vietnam Pro tách theo bảng chữ như bản phân phối gốc; trình duyệt chỉ tải phần cần.
// next/font yêu cầu tham số là hằng viết thẳng nên ba khối dưới không gộp vòng lặp được.
const vietnamese = localFont({
  variable: "--font-be-vietnamese",
  display: "swap",
  adjustFontFallback: false,
  src: [
    { path: "./fonts/vietnamese-400.woff2", weight: "400" },
    { path: "./fonts/vietnamese-500.woff2", weight: "500" },
    { path: "./fonts/vietnamese-600.woff2", weight: "600" },
    { path: "./fonts/vietnamese-700.woff2", weight: "700" },
  ],
  declarations: [
    {
      prop: "unicode-range",
      value:
        "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB",
    },
  ],
});

const latin = localFont({
  variable: "--font-be-latin",
  display: "swap",
  src: [
    { path: "./fonts/latin-400.woff2", weight: "400" },
    { path: "./fonts/latin-500.woff2", weight: "500" },
    { path: "./fonts/latin-600.woff2", weight: "600" },
    { path: "./fonts/latin-700.woff2", weight: "700" },
  ],
  declarations: [
    {
      prop: "unicode-range",
      value:
        "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD",
    },
  ],
});

const latinExt = localFont({
  variable: "--font-be-latin-ext",
  display: "swap",
  adjustFontFallback: false,
  preload: false,
  src: [
    { path: "./fonts/latin-ext-400.woff2", weight: "400" },
    { path: "./fonts/latin-ext-500.woff2", weight: "500" },
    { path: "./fonts/latin-ext-600.woff2", weight: "600" },
    { path: "./fonts/latin-ext-700.woff2", weight: "700" },
  ],
  declarations: [
    {
      prop: "unicode-range",
      value:
        "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF",
    },
  ],
});

export const fontVariables = `${vietnamese.variable} ${latinExt.variable} ${latin.variable}`;
