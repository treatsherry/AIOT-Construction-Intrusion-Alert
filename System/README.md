# 人行道吊掛雙視角警戒｜接線與執行說明

- A 板：正面人物辨識與 HC-SR04 測距。Trig 與 Echo 依實作使用板上標示 GPIO 2、GPIO 1。若模組的 Echo 輸出是 5V，接入 3.3V GPIO 前請做電位轉換。
- B 板：側面警戒區判斷、事件紀錄與照片。
- 電腦端：整合兩路影像、距離門檻、黃色接近提示及紅色跨線警告。

## 開啟方式

1. 將各板目錄的 WiFiCredentials.example.h 複製為 WiFiCredentials.h，填入本地 Wi-Fi 資料。使用 Arduino IDE 選 AMB82-MINI，分別編譯燒錄 A、B 目錄中的 IntrusionAlertPrototype。
2. 讓兩塊板和電腦連至同一網路，從序列監控視窗抄下各板的 WEB URL。
3. 在 System 資料夾執行下列指令，將範例 IP 換成實際值。

       python aiot_dual_camera.py --a 172.20.10.3 --b 172.20.10.4

4. 開啟 http://127.0.0.1:8783/ 並點「啟用語音警報」。可在頁面調整 A 板的接近門檻。

B 板一旦確認跨線即優先顯示紅色警告。A 板的距離是探頭收到的反射物距離。此為室內模擬原型。

