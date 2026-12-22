# 人行道吊掛雙視角警戒系統

以兩台 AMB82-MINI 和 HC-SR04 模擬工地鄰近人行道的警示情境。電腦網頁並排顯示正面與側面視角，並依行人接近或跨線顯示警示。

| 模組 | 功能 |
| --- | --- |
| [A 板韌體](System/A/IntrusionAlertPrototype) | 正面人物辨識和超聲波測距。有人且距離低於門檻時顯示黃色提醒。 |
| [B 板韌體](System/B/IntrusionAlertPrototype) | 側面判斷跨線，觸發優先的紅色警告，並提供事件紀錄及照片功能。 |
| [電腦端監控](System/aiot_dual_camera.py) | 整合兩路影像、門檻設定、警笛與中文語音。 |

[接線與執行說明](System/README.md)

[早期單鏡頭原型](Reference-Single-Camera) 提供原始實作參考。
