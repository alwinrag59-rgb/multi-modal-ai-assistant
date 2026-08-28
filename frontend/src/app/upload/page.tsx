'use client';

import React, { useState, useEffect, useCallback, useRef } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useDropzone } from 'react-dropzone';
import { useAuth } from '@/components/AuthContext';
import { 
  uploadImageFile, 
  deleteUploadedFile, 
  listMyUploads, 
  UploadedFileResponse 
} from '@/services/upload';

interface UploadFileItem {
  id: string;
  file: File;
  previewUrl: string;
  progress: number;
  status: 'pending' | 'uploading' | 'success' | 'error' | 'cancelled';
  errorMsg?: string;
  abortController?: AbortController;
  uploadedRecord?: UploadedFileResponse;
}

export default function UploadPage() {
  const { isAuthenticated, isLoading: isAuthLoading } = useAuth();
  const router = useRouter();
  
  const [files, setFiles] = useState<UploadFileItem[]>([]);
  const [history, setHistory] = useState<UploadedFileResponse[]>([]);
  const [isHistoryLoading, setIsHistoryLoading] = useState(false);
  const [globalError, setGlobalError] = useState('');
  
  // Ref for accessing state in raw window listener
  const filesRef = useRef(files);
  useEffect(() => {
    filesRef.current = files;
  }, [files]);

  // Enforce page-level authentication checks
  useEffect(() => {
    if (!isAuthLoading && !isAuthenticated) {
      router.push('/login');
    }
  }, [isAuthenticated, isAuthLoading, router]);

  // Fetch upload history
  const fetchHistory = useCallback(async () => {
    if (!isAuthenticated) return;
    setIsHistoryLoading(true);
    try {
      const data = await listMyUploads();
      setHistory(data);
    } catch (err: any) {
      setGlobalError('Failed to load upload history.');
    } finally {
      setIsHistoryLoading(false);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    fetchHistory();
  }, [fetchHistory]);

  // ------------------------------------------------------------------------------
  // File addition handler
  // ------------------------------------------------------------------------------
  const addFiles = useCallback((newFiles: File[]) => {
    const items: UploadFileItem[] = newFiles.map(file => {
      // Validate file size (20 MB limit)
      const isOversized = file.size > 20 * 1024 * 1024;
      return {
        id: Math.random().toString(36).substring(7),
        file,
        previewUrl: URL.createObjectURL(file),
        progress: 0,
        status: isOversized ? 'error' : 'pending',
        errorMsg: isOversized ? 'File exceeds maximum allowed size of 20MB.' : undefined
      };
    });
    setFiles(prev => [...prev, ...items]);
  }, []);

  // Dropzone setup
  const onDrop = useCallback((acceptedFiles: File[]) => {
    addFiles(acceptedFiles);
  }, [addFiles]);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'image/jpeg': ['.jpg', '.jpeg'],
      'image/png': ['.png'],
      'image/webp': ['.webp']
    },
    maxSize: 20 * 1024 * 1024 // 20 MB
  });

  // Clipboard Paste handler
  useEffect(() => {
    const handlePaste = (e: ClipboardEvent) => {
      const items = e.clipboardData?.items;
      if (!items) return;
      
      const pastedFiles: File[] = [];
      for (let i = 0; i < items.length; i++) {
        if (items[i].type.startsWith('image/')) {
          const file = items[i].getAsFile();
          if (file) {
            pastedFiles.push(file);
          }
        }
      }
      if (pastedFiles.length > 0) {
        addFiles(pastedFiles);
      }
    };

    window.addEventListener('paste', handlePaste);
    return () => {
      window.removeEventListener('paste', handlePaste);
    };
  }, [addFiles]);

  // Clean up ObjectURLs on unmount to prevent leaks
  useEffect(() => {
    return () => {
      filesRef.current.forEach(item => {
        URL.revokeObjectURL(item.previewUrl);
      });
    };
  }, []);

  // ------------------------------------------------------------------------------
  // Actions
  // ------------------------------------------------------------------------------
  const removeFile = (id: string) => {
    setFiles(prev => {
      const target = prev.find(f => f.id === id);
      if (target) {
        if (target.status === 'uploading' && target.abortController) {
          target.abortController.abort();
        }
        URL.revokeObjectURL(target.previewUrl);
      }
      return prev.filter(f => f.id !== id);
    });
  };

  const uploadSingleFile = async (item: UploadFileItem) => {
    if (item.status === 'success' || item.status === 'uploading' || item.status === 'error' && item.errorMsg?.includes('size')) {
      return;
    }

    const controller = new AbortController();
    
    // Set status to uploading
    setFiles(prev => prev.map(f => f.id === item.id ? { 
      ...f, 
      status: 'uploading', 
      progress: 0, 
      abortController: controller,
      errorMsg: undefined 
    } : f));

    try {
      const result = await uploadImageFile(
        item.file,
        (progressEvent) => {
          const total = progressEvent.total || item.file.size;
          const percent = Math.round((progressEvent.loaded * 100) / total);
          setFiles(prev => prev.map(f => f.id === item.id ? { ...f, progress: percent } : f));
        },
        controller.signal
      );

      setFiles(prev => prev.map(f => f.id === item.id ? { 
        ...f, 
        status: 'success', 
        uploadedRecord: result 
      } : f));
      
      // Refresh history log
      fetchHistory();
    } catch (err: any) {
      if (err.name === 'CanceledError' || err.name === 'AbortError') {
        setFiles(prev => prev.map(f => f.id === item.id ? { ...f, status: 'cancelled', progress: 0 } : f));
      } else {
        const msg = err.response?.data?.message || 'Upload failed.';
        setFiles(prev => prev.map(f => f.id === item.id ? { ...f, status: 'error', errorMsg: msg } : f));
      }
    }
  };

  const cancelUpload = (id: string) => {
    setFiles(prev => prev.map(f => {
      if (f.id === id && f.status === 'uploading' && f.abortController) {
        f.abortController.abort();
        return { ...f, status: 'cancelled', progress: 0 };
      }
      return f;
    }));
  };

  const uploadAll = () => {
    const pending = files.filter(f => f.status === 'pending' || f.status === 'cancelled' || (f.status === 'error' && !f.errorMsg?.includes('size')));
    pending.forEach(item => uploadSingleFile(item));
  };

  const deleteFromHistory = async (id: string) => {
    try {
      await deleteUploadedFile(id);
      setHistory(prev => prev.filter(item => item.id !== id));
    } catch (err: any) {
      setGlobalError(err.response?.data?.message || 'Failed to delete file.');
    }
  };

  if (isAuthLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-zinc-950 text-zinc-400">
        <div className="flex flex-col items-center gap-4">
          <span className="relative flex h-8 w-8">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-teal-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-8 w-8 bg-teal-500" />
          </span>
          <p className="text-sm font-medium tracking-wide">Loading workspace...</p>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) return null;

  return (
    <div className="relative flex min-h-screen flex-col bg-zinc-950 text-zinc-100">
      {/* Glow backgrounds */}
      <div className="absolute top-0 right-0 -z-10 h-[500px] w-[500px] bg-teal-500/5 blur-[120px]" />
      <div className="absolute bottom-0 left-0 -z-10 h-[500px] w-[500px] bg-violet-600/5 blur-[120px]" />

      {/* Navbar */}
      <nav className="border-b border-zinc-800/80 bg-zinc-950/80 backdrop-blur-md sticky top-0 z-50 px-4 py-4 sm:px-6 lg:px-8">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <Link href="/dashboard" className="text-xl font-bold tracking-tight bg-gradient-to-r from-zinc-100 to-teal-300 bg-clip-text text-transparent">
            Multi-Modal AI Assistant
          </Link>
          <div className="flex items-center gap-4">
            <Link href="/dashboard" className="text-sm font-medium text-zinc-400 hover:text-teal-300 transition">
              Dashboard
            </Link>
            <Link href="/profile" className="text-sm font-medium text-zinc-400 hover:text-teal-300 transition">
              Profile
            </Link>
          </div>
        </div>
      </nav>

      {/* Main workspace */}
      <main className="flex-1 max-w-5xl w-full mx-auto px-4 py-12 sm:px-6 lg:px-8 space-y-12 text-left">
        {/* Banner */}
        <div className="space-y-2">
          <h1 className="text-3xl font-extrabold tracking-tight bg-gradient-to-r from-zinc-100 to-teal-300 bg-clip-text text-transparent">
            Multimodal Input Pipeline
          </h1>
          <p className="text-sm text-zinc-400 max-w-xl">
            Securely upload files to the ingestion gateway. Paste images from clipboard, drag & drop files, or browse. Valid files are hashed and cataloged.
          </p>
        </div>

        {globalError && (
          <div className="p-4 rounded-xl border border-rose-500/20 bg-rose-500/5 text-sm text-rose-400">
            {globalError}
          </div>
        )}

        {/* Upload Interface Grid */}
        <div className="grid gap-8 lg:grid-cols-3">
          {/* Left Column: Dropzone & Upload Queues */}
          <div className="lg:col-span-2 space-y-6">
            <div 
              {...getRootProps()} 
              className={`border-2 border-dashed rounded-3xl p-10 text-center cursor-pointer transition-all duration-300 ${
                isDragActive 
                  ? 'border-teal-500 bg-teal-500/5' 
                  : 'border-zinc-800 bg-zinc-900/10 hover:border-zinc-700'
              }`}
            >
              <input {...getInputProps()} />
              <div className="space-y-4">
                <div className="inline-flex h-12 w-12 items-center justify-center rounded-xl bg-zinc-900 border border-zinc-800 text-teal-400">
                  ↑
                </div>
                <div>
                  <p className="text-sm font-bold text-zinc-200">
                    {isDragActive ? 'Drop files here...' : 'Drag & Drop files here'}
                  </p>
                  <p className="text-xs text-zinc-500 mt-1 font-medium">
                    or click to browse. Clipboard pastes (Ctrl+V) supported.
                  </p>
                </div>
                <div className="text-[10px] text-zinc-500 font-semibold uppercase tracking-wider">
                  Allowed: PNG, JPG, JPEG, WEBP (Max 20MB)
                </div>
              </div>
            </div>

            {/* Queue Files List */}
            {files.length > 0 && (
              <div className="space-y-4">
                <div className="flex justify-between items-center">
                  <h3 className="text-sm font-bold text-zinc-400 uppercase tracking-wider">
                    Queue Files ({files.length})
                  </h3>
                  <button
                    onClick={uploadAll}
                    className="text-xs font-bold px-3 py-1.5 rounded-lg bg-teal-500 text-zinc-950 hover:bg-teal-400 transition"
                  >
                    Upload All
                  </button>
                </div>

                <div className="grid gap-3">
                  {files.map((item) => (
                    <div 
                      key={item.id}
                      className="p-4 rounded-2xl border border-zinc-800 bg-zinc-900/20 backdrop-blur-md flex gap-4 items-center justify-between"
                    >
                      {/* Thumbnail Preview */}
                      <img 
                        src={item.previewUrl} 
                        alt="Preview" 
                        className="w-12 h-12 rounded-lg object-cover bg-zinc-950 border border-zinc-800 flex-shrink-0"
                      />

                      {/* File Details & Progress */}
                      <div className="flex-1 min-w-0 space-y-1">
                        <div className="flex items-center justify-between gap-2">
                          <p className="text-xs font-bold text-zinc-300 truncate" title={item.file.name}>
                            {item.file.name}
                          </p>
                          <span className="text-[10px] font-mono text-zinc-500 flex-shrink-0">
                            {(item.file.size / (1024 * 1024)).toFixed(2)} MB
                          </span>
                        </div>

                        {/* Status Label */}
                        <div className="flex items-center gap-2">
                          {item.status === 'uploading' && (
                            <div className="w-full bg-zinc-800 h-1 rounded-full overflow-hidden">
                              <div 
                                className="bg-teal-500 h-full transition-all duration-300"
                                style={{ width: `${item.progress}%` }}
                              />
                            </div>
                          )}
                          {item.status === 'success' && (
                            <span className="text-[10px] font-bold text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 px-1.5 py-0.5 rounded">
                              SUCCESS
                            </span>
                          )}
                          {item.status === 'error' && (
                            <span className="text-[10px] font-bold text-rose-400 bg-rose-500/10 border border-rose-500/20 px-1.5 py-0.5 rounded truncate max-w-[200px]" title={item.errorMsg}>
                              {item.errorMsg || 'ERROR'}
                            </span>
                          )}
                          {item.status === 'cancelled' && (
                            <span className="text-[10px] font-bold text-amber-400 bg-amber-500/10 border border-amber-500/20 px-1.5 py-0.5 rounded">
                              CANCELLED
                            </span>
                          )}
                          {item.status === 'pending' && (
                            <span className="text-[10px] font-bold text-zinc-500 bg-zinc-800 px-1.5 py-0.5 rounded">
                              PENDING
                            </span>
                          )}
                        </div>
                      </div>

                      {/* Actions */}
                      <div className="flex gap-2">
                        {item.status === 'uploading' ? (
                          <button
                            onClick={() => cancelUpload(item.id)}
                            className="text-xs px-2.5 py-1 rounded bg-zinc-800 hover:bg-zinc-700 text-zinc-300"
                          >
                            Cancel
                          </button>
                        ) : (
                          item.status !== 'success' && (
                            <button
                              onClick={() => uploadSingleFile(item)}
                              className="text-xs px-2.5 py-1 rounded bg-teal-500/10 border border-teal-500/20 text-teal-400 hover:bg-teal-500/20"
                            >
                              Upload
                            </button>
                          )
                        )}
                        <button
                          onClick={() => removeFile(item.id)}
                          className="text-xs px-2 py-1 rounded bg-zinc-950 border border-zinc-850 hover:text-rose-400 text-zinc-500"
                          title="Remove from queue"
                        >
                          ✕
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Right Column: Upload History Log */}
          <div className="space-y-6">
            <h3 className="text-sm font-bold text-zinc-400 uppercase tracking-wider">
              Upload History ({history.length})
            </h3>
            
            {isHistoryLoading ? (
              <p className="text-xs text-zinc-500 font-medium">Loading history...</p>
            ) : history.length === 0 ? (
              <div className="p-8 border border-zinc-850 rounded-2xl text-center text-xs text-zinc-500">
                No uploads found in metadata log.
              </div>
            ) : (
              <div className="grid gap-3 max-h-[500px] overflow-y-auto pr-1">
                {history.map((record) => (
                  <div 
                    key={record.id}
                    className="p-3 rounded-xl border border-zinc-900 bg-zinc-900/40 flex gap-3 items-center justify-between"
                  >
                    {/* Render from Secure Reference endpoint */}
                    <img 
                      src={record.secure_reference}
                      alt="Thumbnail" 
                      className="w-10 h-10 rounded-md object-cover bg-zinc-950 border border-zinc-800 flex-shrink-0"
                      onError={(e) => {
                        // Fallback image source if missing
                        (e.target as HTMLImageElement).src = 'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="%233f3f46" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="M21 15l-5-5L5 21"/></svg>';
                      }}
                    />
                    <div className="flex-1 min-w-0">
                      <p className="text-xs font-bold text-zinc-300 truncate" title={record.original_filename}>
                        {record.original_filename}
                      </p>
                      <p className="text-[9px] font-mono text-zinc-500 mt-0.5">
                        {record.width}×{record.height} • {(record.file_size / (1024)).toFixed(1)} KB
                      </p>
                    </div>
                    <button
                      onClick={() => deleteFromHistory(record.id)}
                      className="text-[10px] font-bold px-2 py-1 rounded bg-zinc-900 hover:bg-rose-950/20 hover:text-rose-400 border border-zinc-800 transition"
                      title="Delete file"
                    >
                      Delete
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
