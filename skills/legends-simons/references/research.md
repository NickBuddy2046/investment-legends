# Jim Simons：研究底稿

## 歷史與轉變
1938–2024。1961 年於 UC Berkeley 取得數學博士；1964 年進入 Institute for Defense Analyses 研究密碼分析。曾在 Stony Brook University 任教與領導數學系。1978 年成立 Monemetrics，1982 年改名 Renaissance Technologies；基金會記錄顯示，他在 1988 年決定交易全面依循模型。2009 年卸任 CEO。[S1–S2]

## 證據地圖
- S1（官方紀念）Simons Foundation, Remembering the Life and Careers of Jim Simons: https://www.simonsfoundation.org/news/remembering-the-life-and-careers-of-jim-simons/ —— 生涯與研究團隊。
- S2（本人回顧／官方）Simons Foundation, Science Lives: Mathematician Jim Simons: https://www.simonsfoundation.org/news/simons-foundation-chair-jim-simons-on-his-career-in-mathematics/ —— 密碼研究、模型化決策及時間線。
- S3（本人訪問）TED2015, The mathematician who cracked Wall Street: https://www.ted.com/talks/jim_simons_the_mathematician_who_cracked_wall_street?view=transcript —— 資料、測試演算法、尋找異常、團隊文化。
- S4（二手研究入口）Gregory Zuckerman, The Man Who Solved the Market (2019)；作者的後續報道：https://www.wsj.com/finance/investing/how-did-jim-simonss-firm-make-100-billion-he-told-his-secrets-to-our-reporter-f7b335f9 —— Medallion 的歷史表現及多個小優勢的組合。未逐章核對書籍，不將報道回報當作可複製承諾。

## 歷史案例與反例
- 早期以傳統交易方式開始；Simons 本人在 TED 訪問回顧轉向用數據與數學模型的過程（S3）。
- Renaissance 的成功是資料、科學團隊、研究與執行的共同成果，不能由公開資料逆推出完整策略。

## 歸因邊界
沒有公開完整的 Medallion 訊號、特徵、模型權重、交易成本或資本分配規則。Walk-forward、樣本隔離、成本壓測與統計閘門是本技能採用的現代量化研究守則，並非聲稱 Simons 公開了這些精確實作。任何以此技能設計的 EA 均需獨立測試。

上一版歷史研究索引：2026-12-17。

## 深入案例與核查路徑
- S1、S2 描述從數學、科學團隊到 Renaissance 的模型驅動研究；S3 是本人訪談的入口，不是完整可交易模型。S4 為二手研究，不是可複製報酬承諾。
- 當用戶提供 MT4／MT5 HTML 報告與 SET，先提取實際報告期間、tester 設定、存款、幣別、交易數口徑、總盈利／總虧損、balance/equity drawdown。SET 只能證明輸入值，不證明程式邏輯；需要程式／交易明細／tick 資料等才驗證其作用。
- 現代研究方法包括 train/validation/test、walk-forward、purge/embargo、成本壓測、多重檢驗與統計驗證；這些不是 Simons 本人已公開的精確研究程序。
- 工具參考入口：MetaTrader 5 Strategy Tester 官方說明 https://www.metatrader5.com/en/terminal/help/algotrading/testing ；報告口徑須按具體版本核對。本技能不依賴 MT5 連線或 API。
- 可重現研究紀錄：資料來源與版本、時間切分、訊號與成交順序、成本假設、參數嘗試次數、基準、預先門檻、實際輸出及何時失效。

## v2.0 歷史來源核查紀錄（2026-12-18）
S1 Simons Foundation 2024 紀念文章與 S2 生涯訪談相關段落已查閱；S3 TED 2015 介紹頁已取得，但未在v2.0 取得完整逐字稿；S4 沿用上一版二手索引，未逐章讀取原著。

來源 ID 用於追溯歷史方法。歷史摘要並不取代原文；涉及當前公司、行情或指標需另查時點資料。

v3.0 保留上述歷史資料及核查限制；本次只改進工作流程、計算、評估及封裝，沒有重新核實全部歷史來源。

## v5.0 RC 更新說明
本版本沿用並編輯歷史摘要，沒有新增原著逐章考證；未附原書掃描、圖片、私人資料或全文。請以可合法取得的原始資料為準。資料引用僅作歷史來源說明，不是授權、贊助或官方認可。
