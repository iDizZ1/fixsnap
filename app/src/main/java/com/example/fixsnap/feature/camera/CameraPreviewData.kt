package com.example.fixsnap.feature.camera

import com.example.fixsnap.R

object CameraPreviewData {
    private val evidence = CameraEvidence(
        timestamp = "20.10.2026 · 14:32:07 MSK",
        location = "Лесная, 12, кв. 45 · 55.7512, 37.6184",
        hash = "9f3a…c21e",
    )

    val Capture = CameraUiState(
        room = R.string.property_room_living,
        subject = R.string.room_sofa,
        progressLabel = R.string.camera_item_progress,
        position = 1,
        total = 12,
        scene = CameraScene.Capture(evidence, CameraDetection(R.string.camera_detected_sofa, 98), photoCount = 4),
    )

    val QualityCheck = Capture.copy(
        subject = R.string.room_walls,
        progressLabel = R.string.camera_overview_progress,
        position = 3,
        total = 6,
        scene = CameraScene.QualityCheck(brightness = 18, minimumBrightness = 40),
    )

    val Suggestion = Capture.copy(
        subject = R.string.room_table,
        position = 5,
        scene = CameraScene.Suggestion(
            detection = CameraDetection(R.string.camera_detected_table, 96),
            category = R.string.camera_category_furniture,
            condition = R.string.room_with_defect,
            defect = R.string.camera_sample_defect,
            savedOffline = true,
        ),
    )

    val Inspection = Capture.copy(
        room = R.string.property_room_kitchen,
        subject = R.string.camera_inspection_item,
        progressLabel = R.string.camera_inspection_progress,
        position = 3,
        total = 5,
        scene = CameraScene.Inspection(
            evidence = evidence.copy(timestamp = "20.10.2026 · 13:24:51 MSK", hash = "b71e…04ad"),
            referenceDate = "01.09.2025",
            match = 86,
            opacity = 0.42f,
        ),
    )
}
