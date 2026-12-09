# JLCEDA 网表结构探查

顶层键：['version', 'projectId', 'components', 'designRule', 'differentialPair', 'netClass', 'equalLengthNetGroup', 'differentialPairGroups']

components 数量：294
components 类型：dict

## 第一个器件 `gge3`
器件对象的键：['props', 'altLibs', 'pinInfoMap']
```json
{
  "props": {
    "Add into BOM": "yes",
    "Convert to PCB": "yes",
    "Device": "94159ad02ec9b339",
    "Footprint": "a2cd2b31b9d65ecb",
    "PCB Layer": "Default",
    "Symbol": "1087c24e64950125",
    "Designator": "R1",
    "Name": "={Value}",
    "Reuse Block": "",
    "Group ID": "",
    "Channel ID": "$1I678",
    "Manufacturer": "UNI-ROYAL(厚声)",
    "Manufacturer Part": "0402WGF5101TCE",
    "Supplier": "LCSC",
    "Supplier Part": "C25905",
    "LCSC Part Name": "厚膜电阻 5.1kΩ ±1%",
    "Supplier Footprint": "0402",
    "JLCPCB Part Class": "Basic Part",
    "Datasheet": "https://item.szlcsc.com/datasheet/0402WGF5101TCE/26648.html",
    "Type": "厚膜电阻",
    "Value": "5.1kΩ",
    "Tolerance": "±1%",
    "Power(Watts)": "62.5mW",
    "Voltage-Supply(Max)": "50V",
    "Temperature Coefficient": "±100ppm/℃",
    "Operating Temperature": "-55℃~+155℃",
    "Description": "电阻类型:厚膜电阻;阻值:5.1kΩ;精度:±1%;功率:62.5mW;工作电压:50V;温度系数:±100ppm/℃;",
    "Unique ID": "gge3",
    "3D Model": "98c88bc2b9094f218f3a3e30a7012738|0819f05c4eef4c71ace90d822a990e87",
    "3D Model Title": "R0402_L1.0-W0.5-H0.4",
    "3D Model Transform": "39.37,19.685,0,0,0,0,0,0,0",
    "DeviceName": "0402WGF5101TCE",
    "FootprintName": "R0402"
  },
  "altLibs": {
    "devices": [],
    "footprints": []
  },
  "pinInfoMap": {
    "1": {
      "name": "1",
      "number": "1",
      "net": "CC1",
      "pinClass": "",
      "pinDifferentialPairClass": "",
      "props": {
        "Pin Number": "1"
      }
    },
    "2": {
      "name": "2",
      "number": "2",
      "net": "GND",
      "pinClass": "",
      "pinDifferentialPairClass": "",
      "props": {
        "Pin Number": "2"
      }
    }
  }
}
```

## 顶层 `version`
类型：str，长度：5
```json
"2.0.0"
```

## 顶层 `projectId`
类型：str，长度：64
```json
"585906d64c899799b33e5c7f095ddbf8f43ad70fdb76b9a3c10184c4fecb9983"
```

## 顶层 `designRule`
类型：dict，长度：2
```json
{
  "trackPhysics": {
    "copperThickness1oz": {
      "name": "copperThickness1oz",
      "isDefault": true,
      "unit": "mm",
      "strokeValue": {
        "common": {
          "min": 0.127,
          "max": 2.54,
          "default": 0.254
        }
      }
    },
    "copperThickness2oz": {
      "name": "copperThickness2oz",
      "isDefault": false,
      "unit": "mm",
      "strokeValue": {
        "common": {
          "min": 0.203,
          "max": 2.54,
          "default": 0.254
        }
      }
    }
  },
  "netRule": {
    "GND": {
      "net": "GND",
      "ruleMap": {
        "TrackPhysics": ""
      }
    },
    "VBUS": {
      "net": "VBUS",
      "ruleMap": {
        "TrackPhysics": ""
      }
    },
    "CC1": {
      "net": "CC1",
      "ruleMap": {
        "TrackPhysics": ""
      }
    },
    "USB_DM": {
      "net": "USB_DM",
      "ruleMap": {
        "TrackPhysics": ""
      }
    },
    "USB_DP": {
      "net": "USB_DP",
      "ruleMap": {
        "TrackPhysics": ""
      }
    },
    "CC2": {
      "net": "CC2",
      "ruleMap": {
        "TrackPhysics": ""
      }
    },
    "5V": {
      "net": "5V",
      "ruleMap": {
        "TrackPhysics": ""
      }
    },
    "3V3": {
      "net": "3V3",
      "ruleMap": {
        "TrackPhysics": ""
      }
    },
    "OSC_IN": {
      "net": "OSC_IN",
      "ruleMap": {
        "TrackPhysics": ""
      }
    },
    "OSC_OUT": {
      "net": "OSC_OUT",
      "ruleMap": {
        "TrackPhysics": ""
      }
    },
    "NRST": {
      "net": "NRST",
      "ruleMap": {
        "TrackPhysics": ""
      }
    },
    "KEY": {
      "net": "KEY",
      "ruleMap": {
        "TrackPhysics": ""
      }
    },
    "BOOT1": {
      "net": "BOOT1",
      "ruleMap": {
        "TrackPhysics": ""
      }
    },
    "SCL2": {
      "net": "SCL2",
      "ruleMap": {
        "TrackPhysics": ""
      }
    },
    "SDA2": {
      "net": "SDA2",
      "ruleMap": {
        "TrackPhysics": ""
      }
    },
    "SWDIO
```

## 顶层 `differentialPair`
类型：dict，长度：0
```json
{}
```

## 顶层 `netClass`
类型：dict，长度：0
```json
{}
```

## 顶层 `equalLengthNetGroup`
类型：dict，长度：0
```json
{}
```

## 顶层 `differentialPairGroups`
类型：dict，长度：0
```json
{}
```
