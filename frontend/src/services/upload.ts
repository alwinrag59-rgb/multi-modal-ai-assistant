import { apiClient } from './api';

export interface UploadedFileResponse {
  id: string;
  original_filename: string;
  mime_type: string;
  file_extension: string;
  checksum_sha256: string;
  width: number | null;
  height: number | null;
  file_size: number;
  status: string;
  secure_reference: string;
  created_at: string;
  updated_at: string;
}

/**
 * Uploads an image file to the backend pipeline.
 * Supports progress tracking and cancellation via AbortSignal.
 */
export async function uploadImageFile(
  file: File,
  onUploadProgress?: (progressEvent: any) => void,
  signal?: AbortSignal
): Promise<UploadedFileResponse> {
  const formData = new FormData();
  formData.append('file', file);

  const response = await apiClient.post<UploadedFileResponse>(
    '/uploads/image',
    formData,
    {
      headers: {
        'Content-Type': 'multipart/form-data'
      },
      onUploadProgress,
      signal
    }
  );
  return response.data;
}

/**
 * Lists all active files uploaded by the active session owner.
 */
export async function listMyUploads(): Promise<UploadedFileResponse[]> {
  const response = await apiClient.get<UploadedFileResponse[]>('/uploads');
  return response.data;
}

/**
 * Retrieves metadata details of a specific upload.
 */
export async function getUploadMetadata(fileId: string): Promise<UploadedFileResponse> {
  const response = await apiClient.get<UploadedFileResponse>(`/uploads/${fileId}`);
  return response.data;
}

/**
 * Removes file metadata and storage allocation.
 */
export async function deleteUploadedFile(fileId: string): Promise<{ status: string; message: string }> {
  const response = await apiClient.delete<{ status: string; message: string }>(`/uploads/${fileId}`);
  return response.data;
}

export interface ImageAnalysisResponse {
  id: string;
  upload_id: string;
  ocr_text: string | null;
  detected_language: string | null;
  objects: Array<{
    label: string;
    confidence: number;
    bbox: number[];
  }>;
  scene_description: string | null;
  caption: string | null;
  dominant_colors: Array<{
    hex: string;
    rgb: number[];
    percentage: number;
  }>;
  orientation_degrees: number;
  quality_score: number;
  confidence: number;
  status: string;
  created_at: string;
  updated_at: string;
}

/**
 * Retrieves existing structured visual analysis for an uploaded file.
 */
export async function getImageAnalysis(uploadId: string): Promise<ImageAnalysisResponse> {
  const response = await apiClient.get<ImageAnalysisResponse>(`/images/${uploadId}/analysis`);
  return response.data;
}
