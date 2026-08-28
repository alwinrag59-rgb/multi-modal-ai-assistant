'use client';

import React, { useState, useEffect, useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import { uploadImageFile, deleteUploadedFile, UploadedFileResponse, getImageAnalysis, ImageAnalysisResponse } from '../services/upload';

interface ImageDropzoneProps {
  onImagesChange: (imageIds: string[]) => void;
  uploadedImages: UploadedFileResponse[];
  setUploadedImages: React.Dispatch<React.SetStateAction<UploadedFileResponse[]>>;
}

export const ImageDropzone: React.FC<ImageDropzoneProps> = ({
  onImagesChange,
  uploadedImages,
  setUploadedImages
}) => {
  const [uploadProgress, setUploadProgress] = useState<Record<string, number>>({});
  const [fullscreenImage, setFullscreenImage] = useState<string | null>(null);
  const [zoomLevel, setZoomLevel] = useState<number>(1);
  const [analysisMap, setAnalysisMap] = useState<Record<string, ImageAnalysisResponse>>({});

  const token = typeof window !== 'undefined' ? localStorage.getItem('access_token') || '' : '';
  const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

  const pollAnalysis = useCallback(async (uploadId: string) => {
    let attempts = 0;
    const maxAttempts = 60; // Up to 60 seconds to support model load/execution on CPU
    
    const interval = setInterval(async () => {
      attempts++;
      try {
        const analysis = await getImageAnalysis(uploadId);
        if (analysis && (analysis.status === 'completed' || analysis.status === 'failed')) {
          setAnalysisMap((prev) => ({ ...prev, [uploadId]: analysis }));
          clearInterval(interval);
        }
      } catch (err: any) {
        const isNotFoundError = err?.response?.status === 404 || err?.status === 404;
        if (!isNotFoundError || attempts >= maxAttempts) {
          clearInterval(interval);
          // Set failed placeholder in state to terminate polling and leave "Analyzing..." state
          setAnalysisMap((prev) => ({
            ...prev,
            [uploadId]: {
              id: uploadId,
              upload_id: uploadId,
              ocr_text: '',
              detected_language: '',
              objects: [],
              scene_description: 'Analysis timed out or failed.',
              caption: 'Analysis unavailable.',
              dominant_colors: [],
              orientation_degrees: 0,
              quality_score: 0.0,
              confidence: 0.0,
              status: 'failed',
              created_at: new Date().toISOString(),
              updated_at: new Date().toISOString()
            }
          }));
        }
      }
    }, 1000);
  }, []);

  useEffect(() => {
    uploadedImages.forEach((img) => {
      if (!analysisMap[img.id]) {
        pollAnalysis(img.id);
      }
    });
  }, [uploadedImages, analysisMap, pollAnalysis]);

  // Drag & drop file handler
  const onDrop = useCallback(
    async (acceptedFiles: File[]) => {
      const uploadPromises = acceptedFiles.map(async (file) => {
        const tempId = Math.random().toString(36).substring(7);
        setUploadProgress((prev) => ({ ...prev, [tempId]: 10 }));

        try {
          const res = await uploadImageFile(file, (progressEvent) => {
            const pct = Math.round((progressEvent.loaded * 100) / progressEvent.total);
            setUploadProgress((prev) => ({ ...prev, [tempId]: pct }));
          });

          setUploadedImages((prev) => {
            const next = [...prev, res];
            onImagesChange(next.map((img) => img.id));
            return next;
          });
        } catch (err) {
          console.error('File upload failed:', err);
        } finally {
          setUploadProgress((prev) => {
            const copy = { ...prev };
            delete copy[tempId];
            return copy;
          });
        }
      });

      await Promise.all(uploadPromises);
    },
    [onImagesChange, setUploadedImages]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { 'image/*': [] },
    multiple: true
  });

  // Clipboard paste listener
  const handlePaste = useCallback(
    async (e: ClipboardEvent) => {
      const items = e.clipboardData?.items;
      if (!items) return;

      const files: File[] = [];
      for (let i = 0; i < items.length; i++) {
        if (items[i].type.indexOf('image') !== -1) {
          const file = items[i].getAsFile();
          if (file) files.push(file);
        }
      }

      if (files.length > 0) {
        onDrop(files);
      }
    },
    [onDrop]
  );

  useEffect(() => {
    window.addEventListener('paste', handlePaste);
    return () => {
      window.removeEventListener('paste', handlePaste);
    };
  }, [handlePaste]);

  const handleRemoveImage = async (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      await deleteUploadedFile(id);
      setUploadedImages((prev) => {
        const next = prev.filter((img) => img.id !== id);
        onImagesChange(next.map((img) => img.id));
        return next;
      });
    } catch (err) {
      console.error('Failed to delete image:', err);
    }
  };

  const handleZoomIn = () => setZoomLevel((z) => Math.min(z + 0.25, 3));
  const handleZoomOut = () => setZoomLevel((z) => Math.max(z - 0.25, 0.5));

  return (
    <div className="space-y-4">
      {/* Dropzone Area */}
      <div
        {...getRootProps()}
        className={`border-2 border-dashed rounded-xl p-4 text-center cursor-pointer transition ${
          isDragActive
            ? 'border-blue-500 bg-blue-500/5'
            : 'border-slate-700 hover:border-slate-600 bg-slate-900/40'
        }`}
      >
        <input {...getInputProps()} />
        <div className="flex flex-col items-center justify-center space-y-1">
          <svg className="w-8 h-8 text-slate-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
          </svg>
          <span className="text-xs font-semibold text-slate-300">
            Drag & Drop images here, or paste from clipboard
          </span>
          <span className="text-[10px] text-slate-500">Supports PNG, JPG, JPEG</span>
        </div>
      </div>

      {/* Upload Progress Bar List */}
      {Object.keys(uploadProgress).length > 0 && (
        <div className="space-y-2">
          {Object.entries(uploadProgress).map(([key, value]) => (
            <div key={key} className="space-y-1">
              <div className="flex justify-between text-[10px] font-mono text-slate-400">
                <span>Uploading Image...</span>
                <span>{value}%</span>
              </div>
              <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden">
                <div className="bg-blue-500 h-full transition-all" style={{ width: `${value}%` }} />
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Image Preview List */}
      {uploadedImages.length > 0 && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-3">
            {uploadedImages.map((img) => {
              const imgUrl = `${API_BASE_URL}/api/v1/uploads/${img.id}/file?token=${token}`;
              return (
                <div
                  key={img.id}
                  onClick={() => setFullscreenImage(imgUrl)}
                  className="relative group rounded-xl overflow-hidden border border-slate-800 bg-slate-900 w-20 h-20 cursor-pointer shadow-md"
                >
                  <img
                    src={imgUrl}
                    alt={img.original_filename}
                    className="w-full h-full object-cover"
                  />
                  {/* Delete Hover Button */}
                  <button
                    onClick={(e) => handleRemoveImage(img.id, e)}
                    className="absolute top-1 right-1 p-1 bg-red-600/90 text-white rounded-full opacity-0 group-hover:opacity-100 transition shadow hover:bg-red-500"
                    title="Remove image"
                  >
                    <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                    </svg>
                  </button>
                </div>
              );
            })}
          </div>

          {/* Visual Analysis Details Drawer */}
          <div className="space-y-2.5">
            {uploadedImages.map((img) => {
              const analysis = analysisMap[img.id];
              return (
                <div key={img.id} className="p-3 bg-slate-900 border border-slate-800 rounded-xl flex flex-col space-y-2 text-xs text-left">
                  <div className="flex items-center justify-between text-[11px] font-semibold text-slate-400">
                    <span className="truncate max-w-[200px]">{img.original_filename}</span>
                    {analysis ? (
                      <span className="text-emerald-400 font-mono text-[9px] uppercase tracking-wider bg-emerald-500/10 px-1.5 py-0.5 rounded border border-emerald-500/20">
                        Analysis Completed
                      </span>
                    ) : (
                      <span className="text-amber-400 font-mono text-[9px] uppercase tracking-wider bg-amber-500/10 px-1.5 py-0.5 rounded border border-amber-500/20 animate-pulse">
                        Analyzing...
                      </span>
                    )}
                  </div>
                  {analysis && (
                    <div className="space-y-1.5 pl-1">
                      {analysis.caption && (
                        <p className="text-slate-300 italic">"{analysis.caption}"</p>
                      )}
                      {analysis.ocr_text && (
                        <div className="text-[11px] font-mono text-blue-300 bg-slate-950 p-2 rounded border border-slate-850">
                          <strong className="text-slate-400 text-[10px] uppercase block mb-0.5 font-sans">Extracted OCR:</strong>
                          {analysis.ocr_text}
                        </div>
                      )}
                      {analysis.objects && analysis.objects.length > 0 && (
                        <div className="flex flex-wrap gap-1 items-center">
                          <strong className="text-slate-400 text-[9px] uppercase tracking-wider mr-1">Objects:</strong>
                          {analysis.objects.map((obj, idx) => {
                            const label = typeof obj === 'string' ? obj : (obj.label || 'object');
                            const conf = typeof obj === 'string' ? 90 : ((obj.confidence || 0.9) * 100);
                            return (
                              <span key={idx} className="px-1.5 py-0.5 rounded bg-purple-500/10 text-purple-400 border border-purple-500/20 text-[9px] font-semibold">
                                {label} ({conf.toFixed(0)}%)
                              </span>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Zoom / Fullscreen Modal */}
      {fullscreenImage && (
        <div className="fixed inset-0 z-50 flex flex-col items-center justify-center bg-slate-950/90 p-4">
          <div className="absolute top-4 right-4 flex items-center space-x-3">
            <button
              onClick={handleZoomIn}
              className="p-2 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-lg border border-slate-700 transition"
              title="Zoom In"
            >
              ➕
            </button>
            <button
              onClick={handleZoomOut}
              className="p-2 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-lg border border-slate-700 transition"
              title="Zoom Out"
            >
              ➖
            </button>
            <button
              onClick={() => {
                setFullscreenImage(null);
                setZoomLevel(1);
              }}
              className="p-2 bg-slate-800 hover:bg-slate-750 text-slate-200 rounded-lg border border-slate-700 transition"
              title="Close Fullscreen"
            >
              ✕ Close
            </button>
          </div>
          <div className="flex-1 flex items-center justify-center overflow-hidden w-full h-full">
            <img
              src={fullscreenImage}
              alt="Fullscreen preview"
              className="max-w-full max-h-full object-contain transition-transform"
              style={{ transform: `scale(${zoomLevel})` }}
            />
          </div>
        </div>
      )}
    </div>
  );
};
