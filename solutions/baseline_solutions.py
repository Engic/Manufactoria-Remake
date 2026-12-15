"""存档基线：从 Manufactoria-Save.json 导入的全部成功解法。

生成物（opt/baseline.py），别手改。存档文件本身不进 git，
这份快照就是它的版本化替身；`save_parts` / `save_time` 是存档里
记的最好成绩，`solutions` 是历史里还能跑通的机器。
"""

baseline_records = [
 {
  "level_index": 0,
  "level_name": "Robotoast!",
  "dim": 5,
  "save_parts": 3,
  "save_time": 3,
  "solutions": [
   {
    "record_id": "base_0_1",
    "code": "c12:6f3;c12:7f3;c12:8f3;",
    "parts": 3,
    "time": 57337,
    "source": "save_history",
    "tags": [
     "min_component",
     "fastest"
    ],
    "proof": "元件已到下界 3：入口到出口曼哈顿距离 4，每 tick 走一格，路上 3 个中间格必须摆元件；时间已到下界 57337：8191 个必接受串 × 7 tick + 0 个必拒绝串 × 1 tick"
   }
  ]
 },
 {
  "level_index": 1,
  "level_name": "Robocoffee!",
  "dim": 5,
  "save_parts": 3,
  "save_time": 40953,
  "solutions": [
   {
    "record_id": "base_1_1",
    "code": "p12:6f2;c12:7f3;c12:8f3;",
    "parts": 3,
    "time": 40953,
    "source": "save_history",
    "tags": [
     "min_component"
    ],
    "proof": "元件已到下界 3：入口到出口曼哈顿距离 4，每 tick 走一格，路上 3 个中间格必须摆元件"
   },
   {
    "record_id": "base_1_2",
    "code": "c11:6f3;p12:6f3;c11:7f3;c11:8f3;c11:9f2;",
    "parts": 5,
    "time": 57333,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 2,
  "level_name": "Robolamp!",
  "dim": 7,
  "save_parts": 8,
  "save_time": 216763,
  "solutions": [
   {
    "record_id": "base_2_1",
    "code": "c12:5f2;p13:5f1;c14:5f3;p14:6f2;c12:7f3;p13:7f3;c14:7f0;c12:8f3;c12:9f3;",
    "parts": 9,
    "time": 249319,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_2_2",
    "code": "c12:5f2;p13:5f1;c14:5f3;p14:6f2;c12:7f3;p13:7f5;c14:7f0;c12:8f3;c12:9f3;",
    "parts": 9,
    "time": 249319,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_2_3",
    "code": "c12:5f3;p12:6f2;c12:7f3;p12:8f2;c11:9f3;c12:9f0;c10:10f2;p11:10f7;",
    "parts": 8,
    "time": 218635,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_2_4",
    "code": "c12:5f3;c11:6f3;p12:6f2;p11:7f4;p12:7f3;c13:7f0;c11:8f3;c11:9f3;c11:10f2;",
    "parts": 9,
    "time": 216763,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_2_5",
    "code": "c12:5f3;p12:6f2;c11:7f3;p12:7f3;c13:7f0;c10:8f3;p11:8f3;c12:8f0;c10:9f3;c10:10f2;c11:10f2;",
    "parts": 11,
    "time": 248903,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_2_6",
    "code": "c12:5f3;p12:6f2;c13:6f3;c12:7f2;p13:7f2;c14:7f3;c13:8f2;p14:8f2;c14:9f3;c13:10f0;c14:10f0;",
    "parts": 11,
    "time": 249735,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_2_7",
    "code": "c11:5f3;p12:5f3;c13:5f0;c10:6f3;p11:6f3;c12:6f0;c9:7f3;p10:7f3;c11:7f0;c9:8f3;c9:9f3;c9:10f2;c10:10f2;c11:10f2;",
    "parts": 14,
    "time": 280237,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 3,
  "level_name": "Robofish!",
  "dim": 5,
  "save_parts": 4,
  "save_time": 57337,
  "solutions": [
   {
    "record_id": "base_3_1",
    "code": "c11:6f2;p12:6f3;c12:7f3;c12:8f3;",
    "parts": 4,
    "time": 57337,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 4,
  "level_name": "Robobugs!",
  "dim": 9,
  "save_parts": 21,
  "save_time": 57705,
  "solutions": [
   {
    "record_id": "base_4_1",
    "code": "c10:4f3;p11:4f0;p12:4f3;p13:4f2;c14:4f3;c10:5f3;p11:5f0;c12:5f3;p13:5f2;c14:5f3;c10:6f3;c12:6f3;c14:6f3;c10:7f2;c11:7f2;c12:7f3;c13:7f0;c14:7f0;c12:8f3;c12:9f3;c12:10f3;",
    "parts": 21,
    "time": 57705,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_4_2",
    "code": "c10:3f3;p11:3f4;p13:3f6;c14:3f3;c10:4f3;p11:4f4;p12:4f3;p13:4f6;c14:4f3;c10:5f3;c12:5f3;c14:5f3;c10:6f2;c11:6f2;c12:6f3;c13:6f0;c14:6f0;c12:7f3;c12:8f3;c12:9f3;c12:10f3;",
    "parts": 21,
    "time": 57753,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_4_3",
    "code": "c10:4f3;c11:4f0;p12:4f3;c13:4f2;c14:4f3;p9:5f7;p10:5f7;c12:5f3;p14:5f7;p15:5f7;c9:6f2;c10:6f2;c11:6f2;c12:6f3;c13:6f0;c14:6f0;c15:6f0;c12:7f3;c12:8f3;c12:9f3;c12:10f3;",
    "parts": 21,
    "time": 90417,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_4_4",
    "code": "c9:4f3;c10:4f0;c11:4f0;p12:4f3;c13:4f2;c14:4f2;c15:4f3;p9:5f3;p10:5f3;c12:5f3;p14:5f3;p15:5f3;c9:6f2;c10:6f2;c11:6f2;c12:6f3;c13:6f0;c14:6f0;c15:6f0;c12:7f3;c12:8f3;c12:9f3;c12:10f3;",
    "parts": 23,
    "time": 106797,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 5,
  "level_name": "Robocats!",
  "dim": 9,
  "save_parts": 11,
  "save_time": 356353,
  "solutions": [
   {
    "record_id": "base_5_1",
    "code": "c12:4f3;p12:5f4;c13:5f0;p12:6f4;c13:6f1;c11:7f2;p12:7f3;c13:7f1;c12:8f3;c12:9f3;c12:10f3;",
    "parts": 11,
    "time": 356353,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_5_2",
    "code": "c12:4f3;c13:4f0;p12:5f4;c13:5f1;p12:6f4;c13:6f1;c11:7f2;p12:7f3;c13:7f1;c12:8f3;c12:9f3;c12:10f3;",
    "parts": 12,
    "time": 393221,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_5_3",
    "code": "c10:4f3;p11:4f3;p12:4f3;c13:4f0;c10:5f3;c13:5f1;c9:6f2;p10:6f3;c11:6f2;c12:6f2;c13:6f1;c10:7f3;c10:8f3;c10:9f3;c10:10f3;c10:11f2;c11:11f2;",
    "parts": 17,
    "time": 434177,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_5_4",
    "code": "c11:4f3;p12:4f3;c13:4f0;c11:5f3;c13:5f1;c10:6f3;p11:6f3;c12:6f2;c13:6f1;c10:7f3;c12:7f1;c9:8f2;p10:8f3;c11:8f2;c12:8f1;c10:9f3;c10:10f3;c10:11f2;c11:11f2;",
    "parts": 19,
    "time": 651273,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_5_5",
    "code": "c11:4f3;p12:4f3;c13:4f0;c11:5f3;c13:5f1;c10:6f3;p11:6f3;c12:6f2;c13:6f1;c10:7f3;c13:7f1;c9:8f2;p10:8f3;c11:8f2;c12:8f2;c13:8f1;c10:9f3;c10:10f3;c10:11f2;c11:11f2;",
    "parts": 20,
    "time": 651273,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 6,
  "level_name": "Robobears!",
  "dim": 9,
  "save_parts": 22,
  "save_time": 3,
  "solutions": [
   {
    "record_id": "base_6_1",
    "code": "c11:3f3;c13:3f3;c9:4f3;c10:4f0;p11:4f0;p12:4f3;p13:4f2;c14:4f2;c15:4f3;c9:5f3;p11:5f0;c12:5f3;p13:5f2;c15:5f3;c9:6f3;c11:6f1;c12:6f3;c13:6f1;c15:6f3;c9:7f2;c10:7f2;c11:7f2;c12:7f3;c13:7f0;c14:7f0;c15:7f0;c12:8f3;c12:9f3;c12:10f3;",
    "parts": 29,
    "time": 376849,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_6_2",
    "code": "c11:3f3;c13:3f3;c9:4f3;c10:4f0;p11:4f0;p12:4f3;p13:4f2;c14:4f2;c15:4f3;c9:5f3;p11:5f0;c12:5f3;p13:5f2;c15:5f3;c9:6f3;c11:6f1;c12:6f3;c13:6f1;c15:6f3;c9:7f3;c12:7f3;c15:7f3;c9:8f3;c12:8f3;c15:8f3;c9:9f3;c12:9f3;c15:9f3;c9:10f3;c12:10f3;c15:10f3;c9:11f2;c10:11f2;c11:11f2;c13:11f0;c14:11f0;c15:11f0;",
    "parts": 37,
    "time": 376849,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_6_3",
    "code": "c10:3f3;c14:3f3;c9:4f3;p10:4f0;c11:4f0;p12:4f3;c13:4f2;p14:4f2;c15:4f3;c9:5f3;p10:5f6;c12:5f3;p14:5f4;c15:5f3;c9:6f3;c10:6f1;c12:6f3;c14:6f1;c15:6f3;c9:7f3;c12:7f3;c15:7f3;c9:8f3;c12:8f3;c15:8f3;c9:9f3;c12:9f3;c15:9f3;c9:10f3;c12:10f3;c15:10f3;c9:11f2;c10:11f2;c11:11f2;c13:11f0;c14:11f0;c15:11f0;",
    "parts": 37,
    "time": 385037,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_6_4",
    "code": "c8:3f2;c9:3f2;c10:3f3;c14:3f3;c8:4f1;c9:4f3;p10:4f0;c11:4f0;p12:4f3;c13:4f2;p14:4f2;c15:4f3;c8:5f1;c9:5f3;c10:5f3;c12:5f3;p14:5f4;c15:5f3;c8:6f1;i9:6f6;p10:6f3;c11:6f0;c12:6f3;c14:6f1;c15:6f3;c9:7f3;c12:7f3;c15:7f3;c9:8f3;c12:8f3;c15:8f3;c9:9f3;c12:9f3;c15:9f3;c9:10f3;c12:10f3;c15:10f3;c9:11f2;c10:11f2;c11:11f2;c13:11f0;c14:11f0;c15:11f0;",
    "parts": 43,
    "time": 536603,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_6_5",
    "code": "c8:3f2;c9:3f2;c10:3f3;c14:3f3;c15:3f0;c16:3f0;c8:4f1;c9:4f3;p10:4f0;c11:4f0;p12:4f3;c13:4f2;p14:4f2;c15:4f3;c16:4f1;c8:5f1;c9:5f3;c10:5f3;c12:5f3;c14:5f3;c15:5f3;c16:5f1;c8:6f1;i9:6f6;p10:6f3;c11:6f0;c12:6f3;c13:6f2;p14:6f3;i15:6f7;c16:6f1;c9:7f3;c12:7f3;c15:7f3;c9:8f3;c12:8f3;c15:8f3;c9:9f3;c12:9f3;c15:9f3;c9:10f3;c12:10f3;c15:10f3;c9:11f2;c10:11f2;c11:11f2;c13:11f0;c14:11f0;c15:11f0;",
    "parts": 49,
    "time": 688169,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_6_6",
    "code": "",
    "parts": 22,
    "time": null,
    "source": "save_metadata",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 7,
  "level_name": "RC Cars!",
  "dim": 5,
  "save_parts": 7,
  "save_time": 90097,
  "solutions": [
   {
    "record_id": "base_7_1",
    "code": "b11:6f3;p12:6f3;r13:6f3;c11:7f2;c12:7f3;c13:7f0;c12:8f3;",
    "parts": 7,
    "time": 90097,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 8,
  "level_name": "Robocars!",
  "dim": 7,
  "save_parts": 7,
  "save_time": 450557,
  "solutions": [
   {
    "record_id": "base_8_1",
    "code": "g11:5f2;p12:5f3;y13:5f0;c12:6f3;c12:7f3;c12:8f3;c12:9f3;",
    "parts": 7,
    "time": 450557,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 9,
  "level_name": "Robostilts!",
  "dim": 9,
  "save_parts": 9,
  "save_time": 104441,
  "solutions": [
   {
    "record_id": "base_9_1",
    "code": "g12:4f3;b11:5f2;p12:5f3;r13:5f0;y12:6f3;c12:7f3;c12:8f3;c12:9f3;c12:10f3;",
    "parts": 9,
    "time": 104441,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 10,
  "level_name": "Milidogs!",
  "dim": 7,
  "save_parts": 8,
  "save_time": 335862,
  "solutions": [
   {
    "record_id": "base_10_1",
    "code": "c12:5f3;p12:6f4;c13:6f0;c11:7f2;p12:7f3;c13:7f1;c12:8f3;c12:9f3;",
    "parts": 8,
    "time": 409596,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_10_2",
    "code": "c12:5f3;p12:6f2;p12:7f2;c13:7f3;c12:8f1;c13:8f3;c13:9f3;c13:10f0;",
    "parts": 8,
    "time": 344052,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_10_3",
    "code": "c10:5f2;p11:5f3;p12:5f3;c13:5f0;c11:6f3;c11:7f3;c11:8f3;c11:9f3;c11:10f2;",
    "parts": 9,
    "time": 335862,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_10_4",
    "code": "c11:5f3;p12:5f3;c13:5f0;c11:6f3;c13:6f1;c10:7f2;p11:7f3;c12:7f2;c13:7f1;c11:8f3;c11:9f3;c11:10f2;",
    "parts": 12,
    "time": 581634,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_10_5",
    "code": "c12:5f3;c11:6f3;p12:6f3;c13:6f0;c11:7f3;c13:7f1;c10:8f2;p11:8f3;c12:8f2;c13:8f1;c11:9f3;c11:10f2;",
    "parts": 12,
    "time": 589824,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 11,
  "level_name": "Soldiers!",
  "dim": 9,
  "save_parts": 7,
  "save_time": 122850,
  "solutions": [
   {
    "record_id": "base_11_1",
    "code": "r12:4f3;r12:5f3;r12:6f3;c12:7f3;c12:8f3;c12:9f3;c12:10f3;",
    "parts": 7,
    "time": 122850,
    "source": "save_history",
    "tags": [
     "min_component",
     "fastest"
    ],
    "proof": "元件已到下界 7：入口到出口曼哈顿距离 8，每 tick 走一格，路上 7 个中间格必须摆元件；时间已到下界 122850：8190 个必接受串 × 15 tick + 0 个必拒绝串 × 1 tick"
   }
  ]
 },
 {
  "level_index": 12,
  "level_name": "Officers!",
  "dim": 13,
  "save_parts": 26,
  "save_time": 162534,
  "solutions": [
   {
    "record_id": "base_12_1",
    "code": "g12:2f3;y12:3f3;b9:4f3;r12:4f3;p9:5f6;q10:5f1;y11:5f2;c12:5f3;r9:6f1;g10:6f0;q11:6f7;p12:6f3;q13:6f3;c14:6f3;b11:7f2;c12:7f1;r13:7f0;c14:7f3;r12:8f2;p13:8f7;b14:8f0;c12:9f3;q13:9f3;c12:10f3;c12:11f3;c12:12f3;",
    "parts": 26,
    "time": 162534,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_12_2",
    "code": "g12:2f3;y12:3f3;b9:4f3;r12:4f3;p9:5f6;q10:5f1;y11:5f2;c12:5f3;g13:5f0;r9:6f1;g10:6f0;q11:6f7;p12:6f3;q13:6f3;c14:6f3;b11:7f2;c12:7f1;r13:7f0;c14:7f3;r12:8f2;p13:8f7;b14:8f0;c12:9f3;q13:9f3;c12:10f3;c12:11f3;c12:12f3;",
    "parts": 27,
    "time": 162534,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_12_3",
    "code": "y11:2f3;g12:2f0;b8:3f3;r11:3f3;p8:4f6;q9:4f1;y10:4f2;c11:4f3;g12:4f0;r8:5f1;g9:5f0;q10:5f7;p11:5f3;q12:5f3;c13:5f3;b10:6f2;c11:6f1;r12:6f0;c13:6f3;r11:7f2;p12:7f7;b13:7f0;q12:8f2;c12:9f3;c12:10f3;c12:11f3;c12:12f3;",
    "parts": 27,
    "time": 162534,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 13,
  "level_name": "Generals!",
  "dim": 13,
  "save_parts": 26,
  "save_time": 151883,
  "solutions": [
   {
    "record_id": "base_13_1",
    "code": "r8:1f3;p8:2f2;q9:2f1;c10:2f2;y11:2f3;g12:2f0;b8:3f1;g9:3f0;q10:3f7;p11:3f7;q12:3f3;c13:3f3;r10:4f2;c11:4f1;b12:4f0;c13:4f3;b11:5f2;p12:5f3;r13:5f0;q12:6f2;c12:7f3;c12:8f3;c12:9f3;c12:10f3;c12:11f3;c12:12f3;",
    "parts": 26,
    "time": 151883,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 14,
  "level_name": "Robotanks!",
  "dim": 11,
  "save_parts": 64,
  "save_time": 71082,
  "solutions": [
   {
    "record_id": "base_14_1",
    "code": "c8:3f3;c9:3f0;c10:3f0;c11:3f0;p12:3f3;c13:3f0;c8:4f3;c8:5f3;c10:5f2;c11:5f2;c12:5f3;c14:5f2;c15:5f2;c16:5f3;c8:6f3;c9:6f2;p10:6f2;c12:6f3;c13:6f2;p14:6f2;c16:6f3;c8:7f3;c9:7f1;c10:7f2;c11:7f2;c12:7f3;c13:7f1;c14:7f2;c15:7f2;c16:7f3;c8:8f2;p9:8f2;c12:8f2;p13:8f2;p16:8f2;c17:8f3;c9:9f3;c10:9f2;c11:9f2;c12:9f1;c13:9f3;c14:9f2;c15:9f2;c16:9f3;c17:9f3;c9:10f2;p10:10f2;c12:10f1;c13:10f2;p14:10f2;c16:10f3;c17:10f3;c10:11f2;c11:11f2;c12:11f1;c14:11f2;c15:11f2;c16:11f3;c17:11f3;c13:12f0;c14:12f0;c15:12f0;c16:12f0;c17:12f0;",
    "parts": 64,
    "time": 71082,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 15,
  "level_name": "Robospies!",
  "dim": 9,
  "save_parts": 8,
  "save_time": 106554,
  "solutions": [
   {
    "record_id": "base_15_1",
    "code": "c12:4f3;p12:5f2;p12:6f3;p13:6f1;c12:7f3;c12:8f3;c12:9f3;c12:10f3;",
    "parts": 8,
    "time": 106554,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 16,
  "level_name": "Androids!",
  "dim": 9,
  "save_parts": 14,
  "save_time": 118619,
  "solutions": [
   {
    "record_id": "base_16_1",
    "code": "q10:4f1;c11:4f2;y12:4f3;p10:5f5;r11:5f0;c12:5f3;p10:6f4;c11:6f0;p12:6f3;b10:7f1;c12:7f3;c12:8f3;c12:9f3;c12:10f3;",
    "parts": 14,
    "time": 118619,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 17,
  "level_name": "Robo-children!",
  "dim": 11,
  "save_parts": 25,
  "save_time": 1000000,
  "solutions": [
   {
    "record_id": "base_17_1",
    "code": "",
    "parts": 25,
    "time": null,
    "source": "save_metadata",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 18,
  "level_name": "Police!",
  "dim": 13,
  "save_parts": 54,
  "save_time": 839691,
  "solutions": [
   {
    "record_id": "base_18_1",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;c8:4f2;c9:4f2;c10:4f2;c11:4f2;c12:4f2;c13:4f2;c14:4f3;c15:4f0;c16:4f0;c8:5f1;c9:5f3;y10:5f0;c14:5f3;r15:5f3;c16:5f1;g8:6f1;r9:6f3;q10:6f6;r11:6f3;r12:6f3;c13:6f0;q14:6f2;p15:6f2;c16:6f1;q8:7f2;p9:7f4;p10:7f2;c11:7f0;y12:7f0;p13:7f2;q14:7f4;b15:7f1;b9:8f1;q10:8f2;b11:8f1;b12:8f1;c13:8f0;y14:8f3;c9:9f1;y10:9f0;b13:9f2;p14:9f3;r15:9f0;c12:10f3;c13:10f0;q14:10f7;c12:11f3;c12:12f3;",
    "parts": 54,
    "time": 839691,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_2",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;c8:4f2;c9:4f2;c10:4f2;c11:4f2;c12:4f2;c13:4f2;c14:4f3;c15:4f0;c16:4f0;c8:5f1;c9:5f3;y10:5f0;c14:5f3;r15:5f3;c16:5f1;g8:6f1;r9:6f3;q10:6f6;r11:6f3;c12:6f3;r13:6f0;q14:6f2;p15:6f2;c16:6f1;q8:7f2;p9:7f4;p10:7f2;c11:7f0;y12:7f0;p13:7f2;q14:7f4;b15:7f1;b9:8f1;q10:8f2;b11:8f1;c12:8f1;b13:8f0;y14:8f3;c9:9f1;y10:9f0;b13:9f2;p14:9f3;r15:9f0;c12:10f3;c13:10f0;q14:10f7;c12:11f3;c12:12f3;",
    "parts": 54,
    "time": 839691,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_3",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;c8:4f2;c9:4f2;c10:4f2;c11:4f2;c12:4f2;c13:4f2;c14:4f3;c15:4f0;c16:4f0;c8:5f1;c9:5f3;y10:5f0;c14:5f3;r15:5f3;c16:5f1;g8:6f1;r9:6f3;q10:6f6;r11:6f3;c12:6f3;r13:6f0;q14:6f2;p15:6f2;c16:6f1;q8:7f2;p9:7f4;p10:7f2;c11:7f0;y12:7f0;p13:7f4;q14:7f4;b15:7f1;b9:8f1;q10:8f2;b11:8f1;c12:8f1;b13:8f0;y14:8f3;c9:9f1;y10:9f0;b13:9f2;p14:9f3;r15:9f0;c12:10f3;c13:10f0;q14:10f7;c12:11f3;c12:12f3;",
    "parts": 54,
    "time": 839691,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_4",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;c8:4f2;c9:4f2;c10:4f2;c11:4f2;c12:4f2;c13:4f2;c14:4f3;c15:4f0;c16:4f0;c8:5f1;c9:5f3;y10:5f0;c14:5f3;r15:5f3;c16:5f1;g8:6f1;r9:6f3;q10:6f6;r11:6f3;c12:6f3;b13:6f0;q14:6f2;p15:6f2;c16:6f1;q8:7f2;p9:7f4;p10:7f2;c11:7f0;y12:7f0;p13:7f0;q14:7f4;b15:7f1;b9:8f1;q10:8f2;b11:8f1;c12:8f1;r13:8f0;y14:8f3;c9:9f1;y10:9f0;b13:9f2;p14:9f3;r15:9f0;c12:10f3;c13:10f0;q14:10f7;c12:11f3;c12:12f3;",
    "parts": 54,
    "time": 839691,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_5",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;c8:4f2;c9:4f2;c10:4f2;c11:4f2;c12:4f2;c13:4f2;c14:4f3;c15:4f0;c16:4f0;c8:5f1;c9:5f3;y10:5f0;c14:5f3;r15:5f3;c16:5f1;g8:6f1;r9:6f3;q10:6f6;r11:6f3;c12:6f3;b13:6f0;q14:6f2;p15:6f2;c16:6f1;q8:7f4;p9:7f4;p10:7f2;c11:7f0;y12:7f0;p13:7f0;q14:7f4;b15:7f1;b9:8f1;q10:8f2;b11:8f1;c12:8f1;r13:8f0;y14:8f3;c9:9f1;y10:9f0;b13:9f2;p14:9f3;r15:9f0;c12:10f3;c13:10f0;q14:10f7;c12:11f3;c12:12f3;",
    "parts": 54,
    "time": 839691,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_6",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;c8:4f2;c9:4f2;c10:4f2;c11:4f2;c12:4f2;c13:4f2;c14:4f3;c15:4f0;c16:4f0;c8:5f1;c9:5f3;y10:5f0;c14:5f3;r15:5f3;c16:5f1;g8:6f1;r9:6f3;q10:6f6;r11:6f3;c12:6f3;b13:6f0;q14:6f2;p15:6f2;c16:6f1;q8:7f4;p9:7f4;p10:7f4;c11:7f0;y12:7f0;p13:7f0;q14:7f4;b15:7f1;b9:8f1;q10:8f2;b11:8f1;c12:8f1;r13:8f0;y14:8f3;c9:9f1;y10:9f0;b13:9f2;p14:9f3;r15:9f0;c12:10f3;c13:10f0;q14:10f7;c12:11f3;c12:12f3;",
    "parts": 54,
    "time": 839691,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_7",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;c7:4f2;c8:4f2;c9:4f2;c10:4f2;c11:4f2;c12:4f2;c13:4f2;c14:4f3;c15:4f0;c16:4f0;c7:5f1;c9:5f3;y10:5f0;c14:5f3;r15:5f3;c16:5f1;g7:6f1;r8:6f3;r9:6f3;q10:6f6;r11:6f3;c12:6f3;b13:6f0;q14:6f2;p15:6f2;c16:6f1;q7:7f4;c8:7f0;p9:7f4;p10:7f4;c11:7f0;y12:7f0;p13:7f0;q14:7f4;b15:7f1;b8:8f1;b9:8f1;q10:8f2;b11:8f1;c12:8f1;r13:8f0;y14:8f3;c9:9f1;y10:9f0;b13:9f2;p14:9f3;r15:9f0;c12:10f3;c13:10f0;q14:10f7;c12:11f3;c12:12f3;",
    "parts": 58,
    "time": 865179,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_8",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;c7:4f2;c8:4f2;c9:4f2;c10:4f2;c11:4f2;c12:4f2;c13:4f2;c14:4f3;c15:4f0;c16:4f0;c7:5f1;c9:5f3;y10:5f0;c14:5f3;r15:5f3;c16:5f1;g7:6f1;r8:6f3;r9:6f3;q10:6f6;r11:6f3;c12:6f3;b13:6f0;q14:6f2;p15:6f2;c16:6f1;q7:7f4;p8:7f4;c9:7f0;p10:7f4;c11:7f0;y12:7f0;p13:7f0;q14:7f4;b15:7f1;b8:8f1;b9:8f1;q10:8f2;b11:8f1;c12:8f1;r13:8f0;y14:8f3;c9:9f1;y10:9f0;b13:9f2;p14:9f3;r15:9f0;c12:10f3;c13:10f0;q14:10f7;c12:11f3;c12:12f3;",
    "parts": 58,
    "time": 865179,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_9",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;c6:4f2;c7:4f2;c8:4f2;c9:4f2;c10:4f2;c11:4f2;c12:4f2;c13:4f2;c14:4f3;c15:4f0;c16:4f0;c6:5f1;c10:5f2;c11:5f3;c14:5f3;r15:5f3;c16:5f1;g6:6f1;r7:6f3;r8:6f3;y9:6f0;q10:6f5;r11:6f3;c12:6f3;b13:6f0;q14:6f2;p15:6f2;c16:6f1;q6:7f4;p7:7f4;c8:7f0;p10:7f4;c11:7f0;y12:7f0;p13:7f0;q14:7f4;b15:7f1;b7:8f1;b8:8f1;y9:8f0;q10:8f3;b11:8f1;c12:8f1;r13:8f0;y14:8f3;c10:9f2;c11:9f1;b13:9f2;p14:9f3;r15:9f0;c12:10f3;c13:10f0;q14:10f7;c12:11f3;c12:12f3;",
    "parts": 61,
    "time": 961051,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_10",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;c6:4f2;c7:4f2;c8:4f2;c9:4f2;c10:4f2;c11:4f2;c12:4f2;c13:4f2;c14:4f3;c15:4f0;c16:4f0;c6:5f1;c8:5f3;c9:5f0;y10:5f0;c14:5f3;r15:5f3;c16:5f1;g6:6f1;r7:6f3;r8:6f3;q10:6f6;r11:6f3;c12:6f3;b13:6f0;q14:6f2;p15:6f2;c16:6f1;q6:7f4;p7:7f4;c8:7f0;c9:7f0;p10:7f4;c11:7f0;y12:7f0;p13:7f0;q14:7f4;b15:7f1;b7:8f1;b8:8f1;q10:8f2;b11:8f1;c12:8f1;r13:8f0;y14:8f3;c8:9f1;c9:9f0;y10:9f0;b13:9f2;p14:9f3;r15:9f0;c12:10f3;c13:10f0;q14:10f7;c12:11f3;c12:12f3;",
    "parts": 62,
    "time": 890667,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_11",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;c6:4f2;c7:4f2;c8:4f2;c9:4f2;c10:4f2;c11:4f2;c12:4f2;c13:4f2;c14:4f3;c15:4f0;c16:4f0;c6:5f1;c8:5f3;c9:5f0;y10:5f0;c14:5f3;r15:5f3;c16:5f1;g6:6f1;r7:6f3;r8:6f3;q10:6f6;r11:6f3;c12:6f3;b13:6f0;q14:6f2;p15:6f2;c16:6f1;q6:7f4;p7:7f4;c8:7f0;p10:7f4;c11:7f0;y12:7f0;p13:7f0;q14:7f4;b15:7f1;b7:8f1;b8:8f1;q10:8f2;b11:8f1;c12:8f1;r13:8f0;y14:8f3;c8:9f1;c9:9f0;y10:9f0;b13:9f2;p14:9f3;r15:9f0;c12:10f3;c13:10f0;q14:10f7;c12:11f3;c12:12f3;",
    "parts": 61,
    "time": 890667,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_12",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;c7:4f2;c8:4f2;c9:4f2;c10:4f2;c11:4f2;c12:4f2;c13:4f2;c14:4f3;c15:4f0;c16:4f0;c7:5f1;r9:5f3;y10:5f0;c14:5f3;r15:5f3;c16:5f1;g7:6f1;r8:6f3;c9:6f3;q10:6f6;r11:6f3;c12:6f3;b13:6f0;q14:6f2;p15:6f2;c16:6f1;q7:7f4;p8:7f4;c9:7f0;p10:7f4;c11:7f0;y12:7f0;p13:7f0;q14:7f4;b15:7f1;b8:8f1;c9:8f1;q10:8f2;b11:8f1;c12:8f1;r13:8f0;y14:8f3;b9:9f1;y10:9f0;b13:9f2;p14:9f3;r15:9f0;c12:10f3;c13:10f0;q14:10f7;c12:11f3;c12:12f3;",
    "parts": 58,
    "time": 865179,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_13",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;q10:4f5;g11:4f2;c12:4f2;c13:4f2;c14:4f3;b9:5f2;p10:5f5;r11:5f0;c14:5f3;b8:6f2;c9:6f2;c10:6f1;c11:6f0;r12:6f0;c14:6f3;c15:6f0;c16:6f0;y8:7f1;q9:7f3;p10:7f5;q11:7f7;y12:7f1;c14:7f3;r15:7f3;c16:7f1;b9:8f2;c10:8f1;r11:8f0;c12:8f3;b13:8f0;q14:8f2;p15:8f2;c16:8f1;c10:9f1;c11:9f0;y12:9f0;p13:9f0;q14:9f4;b15:9f1;c12:10f1;r13:10f0;y14:10f3;b13:11f2;p14:11f3;r15:11f0;c12:12f3;c13:12f0;q14:12f7;",
    "parts": 54,
    "time": 839691,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_14",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;q9:4f5;g10:4f2;c11:4f2;c12:4f2;c13:4f2;c14:4f3;b8:5f2;p9:5f5;r10:5f0;c14:5f3;b7:6f2;c8:6f2;c9:6f1;c10:6f0;r11:6f0;c14:6f3;c15:6f0;c16:6f0;y7:7f1;q8:7f3;p9:7f5;q10:7f7;y11:7f1;c14:7f3;r15:7f3;c16:7f1;b8:8f2;c9:8f1;r10:8f0;c12:8f3;b13:8f0;q14:8f2;p15:8f2;c16:8f1;c9:9f1;c10:9f0;c11:9f0;y12:9f0;p13:9f0;q14:9f4;b15:9f1;c12:10f1;r13:10f0;y14:10f3;b13:11f2;p14:11f3;r15:11f0;c12:12f3;c13:12f0;q14:12f7;",
    "parts": 56,
    "time": 865179,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_15",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;q9:4f5;g10:4f2;c11:4f2;c12:4f2;c13:4f2;c14:4f3;b8:5f2;p9:5f5;r10:5f0;c14:5f3;c15:5f0;c16:5f0;b7:6f2;c8:6f2;c9:6f1;c10:6f0;r11:6f0;c14:6f3;r15:6f3;c16:6f1;y7:7f1;q8:7f3;p9:7f5;q10:7f7;y11:7f1;c12:7f3;b13:7f0;q14:7f2;p15:7f2;c16:7f1;b8:8f2;c9:8f1;r10:8f0;c11:8f3;y12:8f0;p13:8f0;q14:8f4;b15:8f1;c9:9f1;c10:9f0;c11:9f0;c12:9f1;r13:9f0;y14:9f3;b13:10f2;p14:10f3;r15:10f0;c13:11f3;q14:11f7;c13:12f3;c13:13f0;",
    "parts": 57,
    "time": 865179,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_16",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;q9:3f5;g10:3f2;c11:3f2;c12:3f3;b13:3f1;g14:3f3;b8:4f2;p9:4f5;r10:4f0;c12:4f2;c13:4f2;c14:4f3;c7:5f2;c8:5f2;c9:5f1;c10:5f0;c11:5f0;c14:5f3;c15:5f0;c16:5f0;b7:6f1;r11:6f1;c14:6f3;r15:6f3;c16:6f1;y7:7f1;q8:7f3;p9:7f5;q10:7f7;y11:7f1;c12:7f3;b13:7f0;q14:7f2;p15:7f2;c16:7f1;b8:8f2;c9:8f1;r10:8f0;c11:8f3;y12:8f0;p13:8f0;q14:8f4;b15:8f1;c9:9f1;c10:9f0;c11:9f0;c12:9f1;r13:9f0;y14:9f3;b13:10f2;p14:10f3;r15:10f0;c13:11f3;q14:11f7;c13:12f3;c13:13f0;",
    "parts": 60,
    "time": 890667,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_17",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;q8:4f5;g9:4f2;c10:4f2;c11:4f2;c12:4f2;c13:4f2;c14:4f3;b7:5f2;p8:5f5;r9:5f0;c14:5f3;c15:5f0;c16:5f0;c6:6f2;c7:6f2;c8:6f1;c9:6f0;c10:6f0;c14:6f3;r15:6f3;c16:6f1;b6:7f1;r10:7f1;c12:7f3;b13:7f0;q14:7f2;p15:7f2;c16:7f1;y6:8f1;q7:8f3;p8:8f5;q9:8f7;y10:8f1;c11:8f3;y12:8f0;p13:8f0;q14:8f4;b15:8f1;b7:9f2;c8:9f1;r9:9f0;c11:9f3;c12:9f1;r13:9f0;y14:9f3;c8:10f1;c9:10f0;c10:10f0;c11:10f0;b13:10f2;p14:10f3;r15:10f0;c13:11f3;q14:11f7;c13:12f3;c13:13f0;",
    "parts": 62,
    "time": 916155,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_18",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;q8:4f5;g9:4f2;c10:4f2;c11:4f2;c12:4f2;c13:4f2;c14:4f3;b7:5f2;p8:5f5;r9:5f0;c14:5f3;c15:5f0;c16:5f0;c6:6f2;c7:6f2;c8:6f1;c9:6f0;c10:6f0;c14:6f3;r15:6f3;c16:6f1;b6:7f1;r10:7f1;c12:7f3;b13:7f0;q14:7f2;p15:7f2;c16:7f1;y6:8f1;q7:8f3;p8:8f5;q9:8f7;y10:8f1;c11:8f3;y12:8f0;p13:8f0;q14:8f4;b15:8f1;b7:9f2;c8:9f1;r9:9f0;c11:9f3;c12:9f1;r13:9f0;y14:9f3;c8:10f1;c11:10f3;b13:10f2;p14:10f3;r15:10f0;c8:11f1;c11:11f3;c13:11f3;q14:11f7;c8:12f1;c9:12f0;c10:12f0;c11:12f0;c13:12f3;c13:13f0;",
    "parts": 66,
    "time": 967131,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_19",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;q8:4f5;g9:4f2;c10:4f2;c11:4f2;c12:4f2;c13:4f2;c14:4f2;c15:4f3;b7:5f2;p8:5f5;r9:5f0;c15:5f3;c16:5f0;c17:5f0;c6:6f2;c7:6f2;c8:6f1;c9:6f0;c10:6f0;c15:6f3;r16:6f3;c17:6f1;b6:7f1;r10:7f1;c12:7f3;c13:7f0;b14:7f0;q15:7f2;p16:7f2;c17:7f1;y6:8f1;q7:8f3;p8:8f5;q9:8f7;y10:8f1;c11:8f3;y12:8f0;p14:8f0;q15:8f4;b16:8f1;b7:9f2;c8:9f1;r9:9f0;c11:9f3;c12:9f1;c13:9f0;r14:9f0;y15:9f3;c8:10f1;c11:10f3;b14:10f2;p15:10f3;r16:10f0;c8:11f1;c11:11f3;c14:11f3;q15:11f7;c8:12f1;c9:12f0;c10:12f0;c11:12f0;c14:12f3;c13:13f0;c14:13f0;",
    "parts": 70,
    "time": 998079,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_20",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;c14:4f2;c15:4f2;c16:4f3;c16:5f3;c17:5f0;c18:5f0;q8:6f5;g9:6f2;c10:6f2;c11:6f2;c12:6f2;c13:6f2;c14:6f2;c15:6f2;c16:6f3;r17:6f3;c18:6f1;b7:7f2;p8:7f5;r9:7f0;c13:7f3;c14:7f0;b15:7f0;q16:7f2;p17:7f2;c18:7f1;c6:8f2;c7:8f2;c8:8f1;c9:8f0;c10:8f0;c12:8f3;y13:8f0;p15:8f0;q16:8f4;b17:8f1;b6:9f1;r10:9f1;c12:9f3;c13:9f1;c14:9f0;r15:9f0;y16:9f3;y6:10f1;q7:10f3;p8:10f5;q9:10f7;y10:10f1;c12:10f3;b15:10f2;p16:10f3;r17:10f0;b7:11f2;c8:11f1;r9:11f0;c12:11f3;c15:11f3;q16:11f7;c8:12f1;c9:12f0;c10:12f0;c11:12f0;c12:12f0;c15:12f3;c13:13f0;c14:13f0;c15:13f0;",
    "parts": 73,
    "time": 978051,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_21",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;c12:4f3;c13:4f0;c14:4f0;c12:5f3;q8:6f5;g9:6f2;c10:6f2;c11:6f2;c12:6f3;c13:6f0;c14:6f0;b7:7f2;p8:7f5;r9:7f0;c12:7f3;r13:7f2;p14:7f1;b15:7f0;r17:7f3;c6:8f2;c7:8f2;c8:8f1;c9:8f0;c10:8f0;c12:8f2;c13:8f2;q14:8f1;q15:8f7;y16:8f2;p17:8f2;q18:8f6;b6:9f1;r10:9f1;b14:9f3;p15:9f3;r16:9f3;b17:9f1;c18:9f3;y6:10f1;q7:10f3;p8:10f5;q9:10f7;y10:10f1;c14:10f3;c16:10f3;c18:10f3;b7:11f2;c8:11f1;r9:11f0;c14:11f2;y15:11f3;c16:11f0;c18:11f3;c8:12f1;c9:12f0;c10:12f0;c11:12f0;c12:12f0;c13:12f0;c14:12f0;c15:12f0;c18:12f3;c13:13f0;c14:13f0;c15:13f0;c16:13f0;c17:13f0;c18:13f0;",
    "parts": 74,
    "time": 974403,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_18_22",
    "code": "y12:2f3;b11:3f2;p12:3f3;r13:3f0;y12:4f3;g12:5f3;q8:6f5;g9:6f2;c10:6f2;c11:6f2;c12:6f3;c13:6f0;c14:6f0;b7:7f2;p8:7f5;r9:7f0;c12:7f3;r13:7f2;p14:7f1;b15:7f0;r17:7f3;c6:8f2;c7:8f2;c8:8f1;c9:8f0;c10:8f0;c12:8f2;c13:8f2;q14:8f1;q15:8f7;y16:8f2;p17:8f2;q18:8f6;b6:9f1;r10:9f1;b14:9f3;p15:9f3;r16:9f3;b17:9f1;c18:9f3;y6:10f1;q7:10f3;p8:10f5;q9:10f7;y10:10f1;c14:10f3;c16:10f3;c18:10f3;b7:11f2;c8:11f1;r9:11f0;c14:11f2;y15:11f3;c16:11f0;c18:11f3;c8:12f1;c9:12f0;c10:12f0;c11:12f0;c12:12f0;c13:12f0;c14:12f0;c15:12f0;c18:12f3;c13:13f0;c14:13f0;c15:13f0;c16:13f0;c17:13f0;c18:13f0;",
    "parts": 70,
    "time": 963483,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 19,
  "level_name": "Judiciary!",
  "dim": 13,
  "save_parts": 68,
  "save_time": 820695,
  "solutions": [
   {
    "record_id": "base_19_1",
    "code": "r13:1f3;y12:2f2;p13:2f2;y14:2f3;b13:3f1;g14:3f3;c15:3f0;c16:3f0;c11:4f3;b12:4f0;b13:4f2;p14:4f3;r15:4f0;c16:4f1;c11:5f3;p12:5f0;q13:5f3;c14:5f0;c16:5f1;b9:6f3;y11:6f3;r12:6f0;y13:6f2;c14:6f3;c16:6f1;q8:7f6;p9:7f0;c10:7f0;q11:7f3;b12:7f3;q13:7f0;b14:7f3;c16:7f1;c8:8f3;r9:8f1;c11:8f2;c12:8f2;p13:8f6;p14:8f6;q15:8f3;c16:8f1;p6:9f5;c7:9f2;y8:9f3;c9:9f0;p10:9f5;r12:9f1;q13:9f4;r14:9f1;c6:10f1;r7:10f3;c8:10f3;r9:10f3;c10:10f1;y13:10f2;c14:10f1;q6:11f6;p7:11f4;p8:11f7;p9:11f2;q10:11f0;b7:12f1;q8:12f2;b9:12f1;q8:13f7;c9:13f2;c10:13f2;c11:13f2;",
    "parts": 68,
    "time": 820695,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 20,
  "level_name": "Teachers!",
  "dim": 13,
  "save_parts": 58,
  "save_time": 697815,
  "solutions": [
   {
    "record_id": "base_20_1",
    "code": "c7:2f2;c8:2f2;c9:2f2;c10:2f2;c11:2f2;y12:2f3;c13:2f0;c14:2f0;c15:2f0;c16:2f0;c17:2f0;c18:2f0;c7:3f1;c12:3f3;b15:3f3;g16:3f3;c18:3f1;c7:4f1;g10:4f3;p12:4f7;c13:4f2;q14:4f6;p15:4f6;q16:4f4;c18:4f1;c7:5f1;p9:5f4;q10:5f4;c11:5f0;q12:5f7;c13:5f3;g14:5f1;g15:5f3;c18:5f1;c7:6f1;c9:6f3;c13:6f3;b14:6f2;p15:6f3;r16:6f0;c18:6f1;c7:7f1;p9:7f7;b10:7f0;c12:7f3;c13:7f0;q15:7f7;c16:7f2;c17:7f2;c18:7f1;c7:8f1;c8:8f0;q9:8f3;c12:8f3;c12:9f3;c12:10f3;c12:11f3;c12:12f3;",
    "parts": 58,
    "time": 697815,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 21,
  "level_name": "Politicians!",
  "dim": 13,
  "save_parts": 30,
  "save_time": 1000000,
  "solutions": [
   {
    "record_id": "base_21_1",
    "code": "",
    "parts": 30,
    "time": null,
    "source": "save_metadata",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 22,
  "level_name": "Academics!",
  "dim": 13,
  "save_parts": 37,
  "save_time": 490497,
  "solutions": [
   {
    "record_id": "base_22_1",
    "code": "g12:2f3;q8:3f1;c9:3f2;c10:3f2;c11:3f2;y12:3f3;c13:3f0;c14:3f0;c15:3f0;q16:3f5;b7:4f2;p8:4f5;r9:4f0;r11:4f3;c12:4f3;b13:4f3;b15:4f2;p16:4f5;r17:4f0;g9:5f1;q10:5f7;p11:5f4;p12:5f7;p13:5f6;q14:5f3;g15:5f1;b11:6f1;c12:6f3;r13:6f1;c12:7f3;c12:8f3;c12:9f3;q12:10f0;r11:11f2;p12:11f7;b13:11f0;q12:12f2;",
    "parts": 37,
    "time": 490497,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 23,
  "level_name": "Engineers!",
  "dim": 13,
  "save_parts": 39,
  "save_time": 100445,
  "solutions": [
   {
    "record_id": "base_23_1",
    "code": "c10:2f2;c11:2f2;y12:2f3;c13:2f0;c14:2f0;q10:3f6;r11:3f3;c12:3f3;b13:3f3;q14:3f0;c9:4f3;p10:4f4;c11:4f0;p12:4f7;c13:4f2;p14:4f6;c15:4f3;c9:5f3;q10:5f2;b11:5f1;c12:5f3;r13:5f1;q14:5f4;c15:5f3;c9:6f3;c12:6f3;c15:6f3;c9:7f2;c10:7f2;c11:7f2;c12:7f3;c13:7f0;c14:7f0;c15:7f0;c12:8f3;c12:9f3;c12:10f3;c12:11f3;c12:12f3;",
    "parts": 39,
    "time": 100445,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 24,
  "level_name": "Roborockets!",
  "dim": 7,
  "save_parts": 7,
  "save_time": 450557,
  "solutions": [
   {
    "record_id": "base_24_1",
    "code": "y12:5f3;r11:6f2;p12:6f3;b13:6f0;q12:7f2;c12:8f3;c12:9f3;",
    "parts": 7,
    "time": 450557,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 25,
  "level_name": "Roboplanes!",
  "dim": 7,
  "save_parts": 7,
  "save_time": 44029,
  "solutions": [
   {
    "record_id": "base_25_1",
    "code": "y12:5f3;b11:6f2;p12:6f3;c13:6f0;q12:7f2;c12:8f3;c12:9f3;",
    "parts": 7,
    "time": 44029,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 26,
  "level_name": "Rocket Planes!",
  "dim": 9,
  "save_parts": 24,
  "save_time": 427989,
  "solutions": [
   {
    "record_id": "base_26_1",
    "code": "y12:4f3;c13:4f0;q14:4f5;c12:5f3;r13:5f2;p14:5f1;b15:5f0;c12:6f3;b13:6f1;b11:7f2;p12:7f3;p13:7f6;r14:7f3;c12:8f3;r13:8f1;c14:8f3;y11:9f3;q12:9f3;c13:9f0;c14:9f0;r10:10f2;p11:10f7;b12:10f0;q11:11f7;",
    "parts": 24,
    "time": 427989,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 27,
  "level_name": "Robomecha!",
  "dim": 11,
  "save_parts": 23,
  "save_time": 1000000,
  "solutions": [
   {
    "record_id": "base_27_1",
    "code": "",
    "parts": 23,
    "time": null,
    "source": "save_metadata",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 28,
  "level_name": "Seraphim",
  "dim": 11,
  "save_parts": 33,
  "save_time": 469644,
  "solutions": [
   {
    "record_id": "base_28_1",
    "code": "q10:3f1;c11:3f2;y12:3f3;c13:3f0;q14:3f5;b9:4f2;p10:4f5;r11:4f0;c12:4f3;b13:4f2;p14:4f5;r15:4f0;g9:5f2;p10:5f6;b11:5f3;c12:5f3;r13:5f3;p14:5f4;g15:5f0;q9:6f4;c10:6f0;p11:6f0;p12:6f3;p13:6f2;c14:6f2;q15:6f2;r11:7f1;q12:7f6;b13:7f1;q12:8f4;c12:9f3;c12:10f3;c12:11f3;",
    "parts": 33,
    "time": 476844,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_28_2",
    "code": "q10:3f1;c11:3f2;y12:3f3;c13:3f0;q14:3f5;b9:4f2;p10:4f5;r11:4f0;c12:4f3;b13:4f2;p14:4f5;r15:4f0;g9:5f2;p10:5f6;b11:5f3;c12:5f3;r13:5f3;p14:5f4;g15:5f0;q9:6f4;c10:6f0;p11:6f0;p12:6f3;p13:6f2;c14:6f2;q15:6f2;r11:7f1;c12:7f3;b13:7f1;c12:8f3;q12:9f6;q12:10f4;c12:11f3;",
    "parts": 33,
    "time": 480444,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_28_3",
    "code": "q10:3f1;c11:3f2;y12:3f3;c13:3f0;q14:3f5;b9:4f2;p10:4f5;r11:4f0;c12:4f3;b13:4f2;p14:4f5;r15:4f0;g9:5f2;p10:5f6;b11:5f3;c12:5f3;r13:5f3;p14:5f4;g15:5f0;q9:6f4;c10:6f0;p11:6f0;p12:6f3;p13:6f2;c14:6f2;q15:6f2;r11:7f1;c12:7f3;b13:7f1;c12:8f3;q12:9f6;q12:10f4;c12:11f3;c17:12f3;",
    "parts": 34,
    "time": 480444,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_28_4",
    "code": "c8:3f2;c9:3f2;c10:3f2;c11:3f2;y12:3f3;c13:3f0;q14:3f5;c8:4f1;c12:4f3;b13:4f2;p14:4f5;r15:4f0;c8:5f1;b11:5f3;c12:5f3;r13:5f3;p14:5f4;g15:5f0;c8:6f1;q10:6f0;p11:6f0;p12:6f3;p13:6f2;c14:6f2;q15:6f2;c8:7f1;b9:7f3;g10:7f3;r11:7f1;c12:7f3;b13:7f1;q8:8f0;p9:8f0;p10:8f3;c12:8f3;r9:9f1;q12:9f6;q12:10f4;c12:11f3;c17:11f3;c17:12f3;",
    "parts": 41,
    "time": 491970,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_28_5",
    "code": "c8:3f2;c9:3f2;c10:3f2;c11:3f2;y12:3f3;c13:3f0;c14:3f0;q15:3f5;c8:4f1;c12:4f3;b14:4f2;p15:4f5;r16:4f0;c8:5f1;b11:5f3;c12:5f3;r13:5f3;p15:5f4;g16:5f0;c8:6f1;q10:6f0;p11:6f0;p12:6f3;p13:6f2;c14:6f2;c15:6f2;q16:6f2;c8:7f1;b9:7f3;g10:7f3;r11:7f1;c12:7f3;b13:7f1;q8:8f0;p9:8f0;p10:8f3;c12:8f3;r9:9f1;q12:9f6;q12:10f4;c12:11f3;c17:11f3;c17:12f3;",
    "parts": 43,
    "time": 505296,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_28_6",
    "code": "c8:3f2;c9:3f2;c10:3f2;c11:3f2;y12:3f3;c13:3f0;c14:3f0;q15:3f5;c8:4f1;b11:4f3;c12:4f3;r13:4f3;b14:4f2;p15:4f5;r16:4f0;c8:5f1;q10:5f0;p11:5f0;p12:5f3;p13:5f2;c14:5f3;p15:5f4;g16:5f0;c8:6f1;b9:6f3;g10:6f3;r11:6f1;c12:6f3;b13:6f1;c14:6f2;c15:6f2;q16:6f2;q8:7f0;p9:7f0;p10:7f3;c12:7f3;r9:8f1;c12:8f3;q12:9f6;q12:10f4;c12:11f3;c17:11f3;c17:12f3;",
    "parts": 43,
    "time": 491970,
    "source": "save_history",
    "tags": [],
    "proof": ""
   },
   {
    "record_id": "base_28_7",
    "code": "c8:3f2;c9:3f2;c10:3f2;c11:3f2;y12:3f3;c13:3f0;c14:3f0;c15:3f0;c16:3f0;c8:4f1;b11:4f3;c12:4f3;r13:4f3;c16:4f1;c8:5f1;q10:5f0;p11:5f0;p12:5f3;p13:5f2;q14:5f6;c16:5f1;c8:6f1;b9:6f3;g10:6f3;r11:6f1;c12:6f3;b13:6f1;g14:6f3;r15:6f3;c16:6f1;q8:7f0;p9:7f0;p10:7f3;c12:7f3;p14:7f3;p15:7f2;q16:7f6;r9:8f1;c12:8f3;b15:8f1;q12:9f6;q12:10f4;c12:11f3;",
    "parts": 43,
    "time": 469644,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 29,
  "level_name": "Ophanim",
  "dim": 13,
  "save_parts": 68,
  "save_time": 127116,
  "solutions": [
   {
    "record_id": "base_29_1",
    "code": "g12:2f3;r12:3f3;c7:4f2;c8:4f2;c9:4f2;c10:4f2;q11:4f5;c12:4f3;q13:4f1;c14:4f0;c15:4f0;c16:4f0;c17:4f0;r7:5f1;p8:5f7;b9:5f1;p10:5f7;b11:5f1;c12:5f3;r13:5f1;p14:5f7;r15:5f1;p16:5f7;b17:5f1;g8:6f1;q9:6f3;g10:6f1;g12:6f3;g14:6f1;q15:6f3;g16:6f1;b7:7f3;q8:7f4;p9:7f5;q10:7f2;r11:7f3;c12:7f3;b13:7f3;q14:7f4;p15:7f5;q16:7f2;r17:7f3;c7:8f2;c8:8f2;c9:8f1;c10:8f0;c11:8f0;c12:8f3;c13:8f2;c14:8f2;c15:8f1;c16:8f0;c17:8f0;c10:9f1;b11:9f2;c12:9f3;r13:9f0;c14:9f1;g10:10f1;q11:10f1;p12:10f3;q13:10f5;g14:10f1;q12:11f5;q13:11f6;c14:11f1;c13:12f3;p13:13f3;",
    "parts": 68,
    "time": 127116,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 },
 {
  "level_index": 30,
  "level_name": "Metatron",
  "dim": 13,
  "save_parts": 82,
  "save_time": 151220,
  "solutions": [
   {
    "record_id": "base_30_1",
    "code": "g12:2f3;r12:3f3;c7:4f2;c8:4f2;c9:4f2;q10:4f3;c11:4f2;c12:4f3;c13:4f0;q14:4f7;c15:4f0;c16:4f0;c17:4f0;r6:5f2;p7:5f1;b8:5f0;b9:5f2;p10:5f5;r11:5f0;c12:5f3;r13:5f2;p14:5f1;b15:5f0;b16:5f2;p17:5f5;r18:5f0;b6:6f1;p7:6f1;b8:6f1;r9:6f1;p10:6f1;b11:6f1;c12:6f3;r13:6f1;p14:6f1;r15:6f1;r16:6f1;p17:6f1;b18:6f1;g7:7f1;q9:7f3;g10:7f1;c11:7f0;g12:7f3;c13:7f2;g14:7f1;q15:7f7;g17:7f1;c7:8f1;q8:8f7;p9:8f5;q10:8f3;c11:8f1;c12:8f3;c13:8f1;q14:8f7;p15:8f1;q16:8f3;c17:8f1;b8:9f2;c9:9f1;r10:9f0;b11:9f2;c12:9f3;r13:9f0;r14:9f2;c15:9f1;b16:9f0;c9:10f1;g10:10f0;q11:10f1;p12:10f3;q13:10f5;g14:10f2;c15:10f1;q12:11f3;q13:11f6;c14:11f1;r12:12f2;p13:12f7;b14:12f0;q13:13f1;",
    "parts": 82,
    "time": 151220,
    "source": "save_history",
    "tags": [],
    "proof": ""
   }
  ]
 }
]
