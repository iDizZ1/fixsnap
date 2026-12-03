package com.example.fixsnap.feature.compare

import com.example.fixsnap.R

object CompareProgressPreviewData {
    val Loading = CompareProgressUiState(
        before = ComparePreviewData.Before,
        after = ComparePreviewData.After,
        pairs = 214,
        percentage = 62,
        rooms = listOf(
            CompareProgressRoom(R.string.property_room_living, CompareRoomProgress.Done(3)),
            CompareProgressRoom(R.string.property_room_bedroom, CompareRoomProgress.Done(0)),
            CompareProgressRoom(R.string.property_room_kitchen, CompareRoomProgress.Running(31, 52)),
            CompareProgressRoom(R.string.property_room_bath, CompareRoomProgress.Queued),
            CompareProgressRoom(R.string.property_room_entry, CompareRoomProgress.Queued),
        ),
    )

    val Completed = Loading.copy(
        percentage = 100,
        rooms = Loading.rooms.map { room ->
            room.copy(progress = if (room.progress is CompareRoomProgress.Done) room.progress else CompareRoomProgress.Done(0))
        },
    )
}
