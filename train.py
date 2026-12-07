import os
import cv2
import numpy as np
import tensorflow as tf
from tensorflow.keras import layers, Model
from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint

# ==========================================
# SETTINGS
# ==========================================

IMG_SIZE = 256
DATASET_PATH = "dataset"
EPOCHS = 50
BATCH_SIZE = 2

# ==========================================
# LOAD DATASET
# ==========================================

images = []
masks = []

print("Loading dataset...")

for folder in sorted(os.listdir(DATASET_PATH)):

    folder_path = os.path.join(DATASET_PATH, folder)

    if not os.path.isdir(folder_path):
        continue

    image_path = os.path.join(folder_path, "top.png")
    mask_path = os.path.join(folder_path, "mask_top.png")

    if not os.path.exists(image_path):
        continue

    if not os.path.exists(mask_path):
        continue

    image = cv2.imread(image_path)
    mask = cv2.imread(mask_path, cv2.IMREAD_GRAYSCALE)

    if image is None or mask is None:
        continue

    image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

    image = cv2.resize(
        image,
        (IMG_SIZE, IMG_SIZE)
    )

    mask = cv2.resize(
        mask,
        (IMG_SIZE, IMG_SIZE),
        interpolation=cv2.INTER_NEAREST
    )

    image = image.astype(np.float32) / 255.0

    # Convert mask to 0 or 1
    mask = (mask > 127).astype(np.float32)

    mask = np.expand_dims(mask, axis=-1)

    images.append(image)
    masks.append(mask)

    print("Loaded:", folder)

images = np.array(images, dtype=np.float32)
masks = np.array(masks, dtype=np.float32)

print()
print("Images shape:", images.shape)
print("Masks shape:", masks.shape)

# ==========================================
# DATA AUGMENTATION
# ==========================================

def augment_data(images, masks):

    aug_images = []
    aug_masks = []

    for image, mask in zip(images, masks):

        # Original
        aug_images.append(image)
        aug_masks.append(mask)

        # Horizontal flip
        aug_images.append(
            np.fliplr(image)
        )

        aug_masks.append(
            np.fliplr(mask)
        )

        # Vertical flip
        aug_images.append(
            np.flipud(image)
        )

        aug_masks.append(
            np.flipud(mask)
        )

        # 90 degree rotation
        aug_images.append(
            np.rot90(image)
        )

        aug_masks.append(
            np.rot90(mask)
        )

    return (
        np.array(aug_images, dtype=np.float32),
        np.array(aug_masks, dtype=np.float32)
    )


images, masks = augment_data(images, masks)

print()
print("After augmentation:")
print("Images shape:", images.shape)
print("Masks shape:", masks.shape)

# ==========================================
# DICE COEFFICIENT
# ==========================================

def dice_coefficient(y_true, y_pred):

    smooth = 1e-6

    y_true = tf.reshape(y_true, [-1])
    y_pred = tf.reshape(y_pred, [-1])

    intersection = tf.reduce_sum(
        y_true * y_pred
    )

    return (
        (2.0 * intersection + smooth)
        /
        (
            tf.reduce_sum(y_true)
            + tf.reduce_sum(y_pred)
            + smooth
        )
    )


# ==========================================
# DICE LOSS
# ==========================================

def dice_loss(y_true, y_pred):

    return 1.0 - dice_coefficient(
        y_true,
        y_pred
    )


# ==========================================
# COMBINED LOSS
# ==========================================

def combined_loss(y_true, y_pred):

    binary_loss = tf.keras.losses.binary_crossentropy(
        y_true,
        y_pred
    )

    return tf.reduce_mean(binary_loss) + dice_loss(
        y_true,
        y_pred
    )


# ==========================================
# U-NET MODEL
# ==========================================

def build_unet():

    inputs = layers.Input(
        shape=(IMG_SIZE, IMG_SIZE, 3)
    )

    # Encoder 1
    c1 = layers.Conv2D(
        32,
        3,
        activation="relu",
        padding="same"
    )(inputs)

    c1 = layers.BatchNormalization()(c1)

    c1 = layers.Conv2D(
        32,
        3,
        activation="relu",
        padding="same"
    )(c1)

    p1 = layers.MaxPooling2D()(c1)

    # Encoder 2
    c2 = layers.Conv2D(
        64,
        3,
        activation="relu",
        padding="same"
    )(p1)

    c2 = layers.BatchNormalization()(c2)

    c2 = layers.Conv2D(
        64,
        3,
        activation="relu",
        padding="same"
    )(c2)

    p2 = layers.MaxPooling2D()(c2)

    # Encoder 3
    c3 = layers.Conv2D(
        128,
        3,
        activation="relu",
        padding="same"
    )(p2)

    c3 = layers.BatchNormalization()(c3)

    c3 = layers.Conv2D(
        128,
        3,
        activation="relu",
        padding="same"
    )(c3)

    p3 = layers.MaxPooling2D()(c3)

    # Bridge
    c4 = layers.Conv2D(
        256,
        3,
        activation="relu",
        padding="same"
    )(p3)

    c4 = layers.BatchNormalization()(c4)

    c4 = layers.Conv2D(
        256,
        3,
        activation="relu",
        padding="same"
    )(c4)

    # Decoder 1
    u5 = layers.UpSampling2D()(c4)

    u5 = layers.Concatenate()([
        u5,
        c3
    ])

    c5 = layers.Conv2D(
        128,
        3,
        activation="relu",
        padding="same"
    )(u5)

    c5 = layers.Conv2D(
        128,
        3,
        activation="relu",
        padding="same"
    )(c5)

    # Decoder 2
    u6 = layers.UpSampling2D()(c5)

    u6 = layers.Concatenate()([
        u6,
        c2
    ])

    c6 = layers.Conv2D(
        64,
        3,
        activation="relu",
        padding="same"
    )(u6)

    c6 = layers.Conv2D(
        64,
        3,
        activation="relu",
        padding="same"
    )(c6)

    # Decoder 3
    u7 = layers.UpSampling2D()(c6)

    u7 = layers.Concatenate()([
        u7,
        c1
    ])

    c7 = layers.Conv2D(
        32,
        3,
        activation="relu",
        padding="same"
    )(u7)

    c7 = layers.Conv2D(
        32,
        3,
        activation="relu",
        padding="same"
    )(c7)

    # Output
    outputs = layers.Conv2D(
        1,
        1,
        activation="sigmoid"
    )(c7)

    model = Model(
        inputs,
        outputs
    )

    return model


# ==========================================
# CREATE MODEL
# ==========================================

model = build_unet()

model.compile(
    optimizer=tf.keras.optimizers.Adam(
        learning_rate=0.0001
    ),
    loss=combined_loss,
    metrics=[
        "accuracy",
        dice_coefficient
    ]
)

print()
print("Model created successfully!")

# ==========================================
# CALLBACKS
# ==========================================

checkpoint = ModelCheckpoint(
    "hair_loss_unet.keras",
    monitor="val_dice_coefficient",
    mode="max",
    save_best_only=True,
    verbose=1
)

early_stop = EarlyStopping(
    monitor="val_loss",
    patience=10,
    restore_best_weights=True,
    verbose=1
)

# ==========================================
# TRAINING
# ==========================================

print()
print("Starting training...")

history = model.fit(
    images,
    masks,
    epochs=EPOCHS,
    batch_size=BATCH_SIZE,
    validation_split=0.2,
    callbacks=[
        checkpoint,
        early_stop
    ],
    shuffle=True
)

# ==========================================
# SAVE FINAL MODEL
# ==========================================

model.save(
    "hair_loss_unet.keras"
)

print()
print("========================================")
print("TRAINING COMPLETED SUCCESSFULLY")
print("========================================")
print("Model saved as:")
print("hair_loss_unet.keras")