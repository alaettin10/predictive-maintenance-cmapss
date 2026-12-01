##  Proje Hakkında

Bu proje, NASA C-MAPSS FD001 veri setini kullanarak uçak motorlarının **Remaining Useful Life (RUL)** değerlerini tahmin eden ve eğitilen modeli FastAPI üzerinden REST API servisi olarak sunan uçtan uca bir Predictive Maintenance projesidir.

Temel amaç, motorların çalışma döngüleri boyunca sensör verilerinde meydana gelen degradation (yıpranma) eğilimlerini analiz ederek motorların kalan faydalı ömrünü tahmin etmektir.

Proje yalnızca model geliştirmeye değil; veri analizi, deneysel karar alma, güvenilir model değerlendirmesi, modüler yazılım mimarisi ve model serving süreçlerine de odaklanmaktadır.

## Projenin Amaçları

- Sensör verilerindeki degradation eğilimlerini belirlemek.
- Zaman serisi tabanlı feature engineering gerçekleştirmek.
- Gereksiz ve tekrarlayan feature'ları belirlemek.
- Motorların kalan faydalı ömrünü tahmin etmek.
- Motor bazlı data leakage riskini azaltmak.
- Teknik kararları Architecture Decision Records (ADR) ile dokümante etmek.
- Eğitilen modeli REST API üzerinden erişilebilir hale getirmek.

## Veri Seti

Projede NASA tarafından yayınlanan **Commercial Modular Aero-Propulsion System Simulation (C-MAPSS)** veri setinin FD001 alt kümesi kullanılmıştır.

Veri seti, uçak motorlarının farklı çalışma döngülerindeki simüle edilmiş sensör ölçümlerini içermektedir.

| Özellik | Açıklama |
|---|---|
| Dataset | NASA C-MAPSS FD001 |
| Training Engines | 100 |
| Test Engines | 100 |
| Operating Conditions | 1 |
| Fault Modes | 1 |
| Sensors | 21 |
| Operational Settings | 3 |
| Prediction Target | Remaining Useful Life (RUL) |
| Problem Type | Regression |

### Veri Seti Kolonları

| Kolon | Açıklama |
|---|---|
| `unit_number` | Motor kimliği |
| `time_in_cycles` | Motorun çalışma döngüsü |
| `op_setting_1–3` | Operasyon ayarları |
| `sensor_1–21` | Sensör ölçümleri |
| `RUL` | Motorun kalan faydalı ömrü |
| `RUL_target` | Model eğitiminde kullanılan hedef değişken |

## 🏗️ Project Architecture

```text
                 NASA C-MAPSS FD001
                         │
                         ▼
                Exploratory Data Analysis
                         │
                         ▼
                   Data Preprocessing
                         │
                         ▼
                  RUL Target Creation
                         │
                         ▼
                  Feature Engineering
                         │
                         ▼
                   Feature Selection
                         │
                         ▼
                   XGBoost Regressor
                         │
                         ▼
                  GroupKFold Validation
                         │
                         ▼
                  Final Model Training
                         │
                         ▼
                 Evaluation & Error Analysis
                         │
                         ▼
                   Model Serialization
                         │
                         ▼
                   FastAPI REST API
                         │
                         ▼
                    RUL Prediction
```

## Exploratory Data Analysis

Model geliştirme öncesinde veri setinin yapısını ve sensörlerin motor degradation sürecindeki davranışlarını anlamak amacıyla kapsamlı veri analizi gerçekleştirilmiştir.

İncelenen başlıca konular:

- Sensör dağılımları ve varyansları
- Motor yaşam döngüleri
- Sensörlerin zaman içerisindeki değişimleri
- Sensörler arasındaki korelasyonlar
- Sensörlerin RUL ile ilişkileri
- RUL dağılımı
- Degradation eğilimleri

### Sabit Sensörlerin Çıkarılması

Varyansı sıfır veya sıfıra yakın olan aşağıdaki sensörler belirlenmiştir:

```text
sensor_1
sensor_5
sensor_6
sensor_10
sensor_16
sensor_18
sensor_19
```

Bu sensörler FD001 veri setinde ayırt edici bilgilerinin sınırlı olması nedeniyle feature setinden çıkarılmıştır.

**Decision Record:** ADR-001

## Feature Engineering

Sensör verilerindeki kısa süreli dalgalanmaları azaltmak ve zaman içerisindeki degradation davranışlarını daha iyi temsil etmek amacıyla 10 cycle uzunluğunda rolling window kullanılmıştır.

Değerlendirilen feature türleri:

| Feature | Amaç |
|---|---|
| Raw Sensor Values | Anlık sensör ölçümlerini temsil etmek |
| Rolling Mean | Gürültüyü azaltmak ve genel eğilimi yakalamak |
| Rolling Standard Deviation | Sensör değişkenliğini ölçmek |
| Rolling Trend | Sensörlerin değişim yönünü temsil etmek |

### Rolling Mean ve Trend

Motor 1 üzerinde `sensor_11` için yapılan analizde aşağıdaki Pearson korelasyonları elde edilmiştir:

| Feature | RUL Correlation |
|---|---:|
| `sensor_11` | -0.842 |
| `sensor_11_rolling_mean_10` | -0.901 |
| `sensor_11_trend_10` | -0.618 |

Rolling mean feature'ının ilgili motorda RUL ile daha güçlü bir negatif korelasyona sahip olduğu gözlemlenmiştir.

Ancak tek bir motor üzerinden elde edilen korelasyon sonucunun genellenebilirliği sınırlı olduğundan feature'ların faydası model validation sonuçlarıyla birlikte değerlendirilmiştir.

**Decision Record:** ADR-004

### Rolling Standard Deviation

Rolling standard deviation feature'ları sensör değişkenliğinin RUL tahminine katkısını değerlendirmek amacıyla incelenmiştir.

En yüksek mutlak korelasyon:

```text
sensor_9_rolling_std_10 → -0.227
```

Bu sonuç rolling standard deviation feature'larının RUL ile doğrudan doğrusal ilişkisinin genel olarak zayıf olduğunu göstermektedir.

Bununla birlikte düşük doğrusal korelasyonun, doğrusal olmayan modeller açısından tek başına yetersiz feature anlamına gelmediği göz önünde bulundurulmuştur.

**Decision Record:** ADR-005

## Feature Selection

Feature selection aşamasında korelasyon analizi ve model tabanlı feature importance yöntemlerinden yararlanılmıştır.

### Redundant Feature Elimination

`sensor_9` ve `sensor_14` arasında yüksek korelasyon tespit edilmiştir.

```text
Correlation(sensor_9, sensor_14) = 0.963
```

Sensörlerin RUL ile ilişkileri:

| Sensor | RUL Correlation |
|---|---:|
| `sensor_9` | -0.390 |
| `sensor_14` | -0.307 |

Tekrarlayan bilgiyi azaltmak amacıyla RUL ile daha güçlü mutlak korelasyona sahip olan `sensor_9` tutulmuş, `sensor_14` feature setinden çıkarılmıştır.

**Decision Record:** ADR-002

## RUL Target Engineering

Training veri setindeki gerçek RUL değerleri, her motorun son çalışma döngüsü kullanılarak hesaplanmaktadır.

```text
RUL = Maximum Engine Cycle - Current Cycle
```

Motorların erken yaşam dönemlerinde degradation sinyallerinin daha belirsiz olması nedeniyle piecewise RUL target yaklaşımı kullanılmıştır.

```python
RUL_target = min(RUL, 125)
```

```text
RUL > 125  → RUL_target = 125
RUL ≤ 125  → RUL_target = RUL
```

Bu yaklaşımın amacı, modelin erken yaşam dönemindeki belirsiz bölgeler yerine degradation sinyallerinin daha belirgin olduğu bölgelere odaklanmasını sağlamaktır.

Gerçek RUL değerleri korunmuş ve model eğitimi için ayrı bir `RUL_target` değişkeni oluşturulmuştur.

**Decision Record:** ADR-003

## Model Development

RUL tahmini için gradient boosting tabanlı **XGBoost Regressor** kullanılmıştır.

Model geliştirme sürecinde farklı hyperparameter kombinasyonları değerlendirilmiştir.

### Final Model Configuration

```python
XGBRegressor(
    n_estimators=200,
    max_depth=3,
    learning_rate=0.03,
    subsample=1.0,
    colsample_bytree=0.6,
    random_state=42,
    objective="reg:squarederror"
)
```

Final model, feature engineering ve feature selection aşamalarından sonra oluşturulan feature seti kullanılarak eğitilmiştir.

Eğitilen model yeniden kullanılabilmesi ve API üzerinden tahmin sunabilmesi amacıyla Joblib formatında saklanmaktadır.

```text
models/xgb_rul_model.joblib
```

##  Validation Strategy

Modelin daha önce görmediği motorlar üzerindeki genelleme performansını değerlendirmek amacıyla **GroupKFold Cross Validation** kullanılmıştır.

Grouping variable:

```python
groups = df["unit_number"]
```

Standart random splitting yaklaşımında aynı motora ait farklı çalışma döngüleri hem training hem de validation setinde bulunabilir.

Bu durum model performansının olduğundan daha yüksek görünmesine neden olabilir.

GroupKFold yaklaşımı ile aynı motora ait gözlemlerin training ve validation fold'ları arasında paylaşılması engellenmiştir.

Böylece motor bazlı data leakage riski azaltılmıştır.

## Model Performance

Final modelin test veri setindeki performansı:

| Metric | Test Result |
|---|---:|
| Mean Absolute Error (MAE) | **33.80 cycles** |
| Root Mean Squared Error (RMSE) | **45.11 cycles** |

### Performance Interpretation

- **MAE:** Model tahminlerinin gerçek RUL değerlerinden ortalama 33.80 cycle mutlak sapmaya sahip olduğunu göstermektedir.
- **RMSE:** Büyük tahmin hatalarına daha fazla ağırlık vererek modelin yüksek sapmalara karşı davranışını değerlendirmektedir.

Elde edilen sonuçlar modelin mevcut performansı için bir referans oluşturmaktadır. Özellikle büyük tahmin hatalarının azaltılması ve farklı motorlardaki genelleme performansının geliştirilmesi hedeflenmektedir.

## Error Analysis

Model performansı yalnızca toplu hata metrikleri üzerinden değil, tahminlerin dağılımı ve motor bazlı hata davranışları üzerinden de incelenmiştir.

Her test gözlemi için:

- Actual RUL
- Predicted RUL
- Prediction Error
- Absolute Error

değerleri hesaplanmıştır.

### Actual vs Predicted RUL

Gerçek RUL değerleri ile model tahminleri scatter plot kullanılarak karşılaştırılmıştır.

Grafikteki `y = x` referans çizgisi ideal tahmin durumunu temsil etmektedir.

### Prediction Error Distribution

Model hatalarının dağılımı histogram kullanılarak incelenmiştir.

Bu analiz, tahmin sapmalarının yoğunlaştığı bölgeleri ve büyük hata değerlerini değerlendirmek amacıyla gerçekleştirilmiştir.

### Engine-Level Error Analysis

Motor bazında ortalama ve maksimum mutlak hata değerleri incelenerek modelin hangi motorlarda daha fazla hata yaptığı araştırılmıştır.

## Model Serving with FastAPI

Eğitilen XGBoost modeli FastAPI kullanılarak REST API servisine dönüştürülmüştür.

Bu sayede model, notebook ortamına bağımlı kalmadan API üzerinden tahmin sunabilmektedir.

### Inference Pipeline

```text
Incoming Sensor Data
         │
         ▼
   FastAPI Service
         │
         ▼
    Preprocessing
         │
         ▼
    Model Inference
         │
         ▼
  Predicted RUL (JSON)
```

API servisinin temel amacı:

- Eğitilmiş modeli yeniden eğitim gerektirmeden kullanmak.
- Model inference sürecini eğitim sürecinden ayırmak.
- Tahminleri REST API üzerinden erişilebilir hale getirmek.
- Makine öğrenmesi pipeline'ını uygulama ortamına taşımak.

FastAPI tarafından sağlanan interaktif Swagger UI üzerinden API dokümantasyonu incelenebilir ve tanımlanmış endpoint'ler test edilebilir.

## Project Structure

```text
predictive-maintenance-cmapss/
│
├── data/
│   └── raw/
│       ├── train_FD001.txt
│       ├── test_FD001.txt
│       └── RUL_FD001.txt
│
├── models/
│   └── xgb_rul_model.joblib
│
├── src/
│   ├── preprocess.py
│   ├── train.py
│   └── main.py
│
├── 01_data_exploration.ipynb
│
├── ADR-001-remove-constant-sensors.md
├── ADR-002-remove-sensor-14.md
├── ADR-003-rul-target-clipping.md
├── ADR-004-use-of-rolling-mean-and-trend-features.md
├── ADR-005-evaluation-of-rolling-standard-deviation.md
│
├── requirements.txt
├── README.md
└── .gitignore
```

### Module Responsibilities

| Module | Responsibility |
|---|---|
| `01_data_exploration.ipynb` | EDA, deneyler ve hata analizi |
| `src/preprocess.py` | Veri hazırlama ve feature engineering |
| `src/train.py` | Model eğitimi ve validation |
| `src/main.py` | FastAPI inference servisi |
| `models/` | Eğitilmiş model artifact'ları |
| `data/raw/` | Ham veri setleri |
| `ADR-*.md` | Teknik kararların dokümantasyonu |


##  Installation

### 1. Clone Repository

```bash
git clone https://github.com/alaettin10/predictive-maintenance-cmapss.git
cd predictive-maintenance-cmapss
python -m venv .venv
```

### 2. Create Virtual Environment

```bash
python -m venv .venv
```

Linux / macOS:

```bash
source .venv/bin/activate
```

Windows:

```bash
.venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

## ▶️ Usage

### Exploratory Data Analysis

```bash
jupyter notebook 01_data_exploration.ipynb
```

Notebook içerisinde veri analizi, feature engineering, model deneyleri ve hata analizi gerçekleştirilebilir.

### Model Training

```bash
python -m src.train
```

### Start API Server

```bash
uvicorn src.main:app --reload
```

### API Documentation

Sunucu başlatıldıktan sonra interaktif API dokümantasyonuna aşağıdaki adreslerden erişilebilir:

| Interface | URL |
|---|---|
| Swagger UI | http://127.0.0.1:8000/docs |
| ReDoc | http://127.0.0.1:8000/redoc |

## 📝 Architecture Decision Records

Proje kapsamında alınan önemli teknik kararlar Architecture Decision Record (ADR) yaklaşımı kullanılarak dokümante edilmiştir.

Bu yaklaşım kararların yalnızca sonuçlarını değil, gerekçelerini ve değerlendirme süreçlerini de kayıt altına almayı amaçlamaktadır.

| ADR | Decision |
|---|---|
| ADR-001 | [Remove Constant Sensors](ADR-001-remove-constant-sensors.md) |
| ADR-002 | [Remove Sensor 14](ADR-002-remove-sensor-14.md) |
| ADR-003 | [RUL Target Clipping](ADR-003-rul-target-clipping.md) |
| ADR-004 | [Use of Rolling Mean and Trend Features](ADR-004-use-of-rolling-mean-and-trend-features.md) |
| ADR-005 | [Evaluation of Rolling Standard Deviation](ADR-005-evaluation-of-rolling-standard-deviation.md) |




**Predictive Maintenance | Machine Learning | Time Series | RUL Estimation | FastAPI | Model Serving**
