package com.example.fixsnap.data.media

import com.example.fixsnap.core.network.FixsnapApi
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.File
import java.util.UUID

class MediaRepository(private val api: FixsnapApi) {
    suspend fun uploadItemPhoto(contractId: String, itemId: String, file: File, revision: Long, uploadId: UUID = UUID.randomUUID()) =
        api.uploadItemPhoto(
            contractId,
            itemId,
            MultipartBody.Part.createFormData("file", file.name, file.asRequestBody("image/jpeg".toMediaType())),
            uploadId.toString().toRequestBody("text/plain".toMediaType()),
            revision.toString().toRequestBody("text/plain".toMediaType()),
            "CAMERA".toRequestBody("text/plain".toMediaType()),
        )
}
