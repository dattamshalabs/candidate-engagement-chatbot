import { useState, useRef } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Upload, FileText, CheckCircle, Clock, Trash2, AlertCircle } from 'lucide-react';
import { documentsApi } from '../services/api';

interface DocumentRequirement {
  type: string;
  name: string;
  required: boolean;
  uploaded: boolean;
  verified: boolean;
}

interface UploadedDocument {
  id: number;
  doc_type: string;
  filename: string;
  file_size: number;
  uploaded_at: string;
  verified: boolean;
}

export default function Documents() {
  const [selectedType, setSelectedType] = useState<string>('');
  const [dragOver, setDragOver] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();

  // Fetch document requirements
  const { data: requirements, isLoading: loadingReqs, error: reqError } = useQuery({
    queryKey: ['documentRequirements'],
    queryFn: async () => {
      const response = await documentsApi.getRequirements();
      return response.data;
    },
  });

  // Fetch uploaded documents
  const { data: documents, isLoading: loadingDocs } = useQuery({
    queryKey: ['uploadedDocuments'],
    queryFn: async () => {
      const response = await documentsApi.list();
      return response.data;
    },
  });

  // Upload mutation
  const uploadMutation = useMutation({
    mutationFn: async ({ docType, file }: { docType: string; file: File }) => {
      return await documentsApi.upload(docType, file);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documentRequirements'] });
      queryClient.invalidateQueries({ queryKey: ['uploadedDocuments'] });
      setSelectedType('');
    },
  });

  // Delete mutation
  const deleteMutation = useMutation({
    mutationFn: async (documentId: number) => {
      return await documentsApi.delete(documentId);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documentRequirements'] });
      queryClient.invalidateQueries({ queryKey: ['uploadedDocuments'] });
    },
  });

  const handleFileSelect = (file: File) => {
    if (!selectedType) {
      alert('Please select a document type first');
      return;
    }
    uploadMutation.mutate({ docType: selectedType, file });
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFileSelect(file);
  };

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  };

  // Handle 403 error (not offered candidate)
  if (reqError) {
    return (
      <div className="p-6 max-w-4xl mx-auto">
        <div className="bg-yellow-50 border border-yellow-200 rounded-xl p-6 text-center">
          <AlertCircle className="mx-auto h-12 w-12 text-yellow-500 mb-4" />
          <h2 className="text-lg font-semibold text-gray-800 mb-2">
            Document Upload Not Available
          </h2>
          <p className="text-gray-600">
            Document upload is available only after you have accepted an offer.
            Please check back once your offer is confirmed.
          </p>
        </div>
      </div>
    );
  }

  if (loadingReqs || loadingDocs) {
    return (
      <div className="p-6">
        <div className="animate-pulse space-y-4">
          <div className="h-8 bg-gray-200 rounded w-1/4" />
          <div className="h-48 bg-gray-200 rounded" />
        </div>
      </div>
    );
  }

  const reqDocs: DocumentRequirement[] = requirements?.documents || [];
  const uploadedDocs: UploadedDocument[] = documents || [];
  const completionPct = requirements?.completion_percentage || 0;

  return (
    <div className="p-6 max-w-4xl mx-auto">
      <h1 className="text-2xl font-bold text-gray-800 mb-2">Document Submission</h1>
      <p className="text-gray-600 mb-6">
        Upload your documents for verification before joining.
      </p>

      {/* Progress */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 mb-6">
        <div className="flex items-center justify-between mb-2">
          <span className="text-sm font-medium text-gray-700">Completion Progress</span>
          <span className="text-sm font-bold text-blue-600">{completionPct.toFixed(0)}%</span>
        </div>
        <div className="w-full bg-gray-200 rounded-full h-2">
          <div
            className="bg-blue-600 h-2 rounded-full transition-all duration-300"
            style={{ width: `${completionPct}%` }}
          />
        </div>
      </div>

      {/* Upload Section */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 mb-6">
        <h2 className="text-lg font-semibold text-gray-800 mb-4">Upload Document</h2>

        {/* Document Type Selector */}
        <div className="mb-4">
          <label className="block text-sm font-medium text-gray-700 mb-2">
            Select Document Type
          </label>
          <select
            value={selectedType}
            onChange={(e) => setSelectedType(e.target.value)}
            className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500"
          >
            <option value="">Choose a type...</option>
            {reqDocs
              .filter((d) => !d.uploaded)
              .map((doc) => (
                <option key={doc.type} value={doc.type}>
                  {doc.name} {doc.required ? '(Required)' : '(Optional)'}
                </option>
              ))}
          </select>
        </div>

        {/* Drop Zone */}
        <div
          onDrop={handleDrop}
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onClick={() => fileInputRef.current?.click()}
          className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-colors ${
            dragOver
              ? 'border-blue-500 bg-blue-50'
              : 'border-gray-300 hover:border-gray-400'
          }`}
        >
          <Upload className="mx-auto h-10 w-10 text-gray-400 mb-4" />
          <p className="text-gray-600 mb-1">
            Drag and drop your file here, or click to browse
          </p>
          <p className="text-sm text-gray-400">
            PDF, JPG, PNG up to 10MB
          </p>
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.jpg,.jpeg,.png,.doc,.docx"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) handleFileSelect(file);
            }}
            className="hidden"
          />
        </div>

        {uploadMutation.isPending && (
          <div className="mt-4 flex items-center gap-2 text-blue-600">
            <div className="animate-spin h-4 w-4 border-2 border-blue-600 border-t-transparent rounded-full" />
            Uploading...
          </div>
        )}
      </div>

      {/* Requirements Checklist */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 mb-6">
        <h2 className="text-lg font-semibold text-gray-800 mb-4">Required Documents</h2>

        <div className="space-y-3">
          {reqDocs.map((doc) => (
            <div
              key={doc.type}
              className="flex items-center justify-between py-2 border-b border-gray-100 last:border-0"
            >
              <div className="flex items-center gap-3">
                <FileText size={18} className="text-gray-400" />
                <span className="text-gray-800">
                  {doc.name}
                  {doc.required && (
                    <span className="text-red-500 ml-1">*</span>
                  )}
                </span>
              </div>
              <div>
                {doc.verified ? (
                  <span className="flex items-center gap-1 text-green-600 text-sm">
                    <CheckCircle size={16} />
                    Verified
                  </span>
                ) : doc.uploaded ? (
                  <span className="flex items-center gap-1 text-yellow-600 text-sm">
                    <Clock size={16} />
                    Pending Review
                  </span>
                ) : (
                  <span className="text-gray-400 text-sm">Not uploaded</span>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Uploaded Documents */}
      {uploadedDocs.length > 0 && (
        <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
          <h2 className="text-lg font-semibold text-gray-800 mb-4">Uploaded Documents</h2>

          <div className="space-y-3">
            {uploadedDocs.map((doc) => (
              <div
                key={doc.id}
                className="flex items-center justify-between py-3 px-4 bg-gray-50 rounded-lg"
              >
                <div className="flex items-center gap-3">
                  <FileText size={20} className="text-blue-600" />
                  <div>
                    <p className="font-medium text-gray-800">{doc.filename}</p>
                    <p className="text-sm text-gray-500">
                      {formatFileSize(doc.file_size)} - {new Date(doc.uploaded_at).toLocaleDateString()}
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => {
                    if (confirm('Are you sure you want to delete this document?')) {
                      deleteMutation.mutate(doc.id);
                    }
                  }}
                  className="p-2 text-red-500 hover:bg-red-50 rounded-lg transition-colors"
                >
                  <Trash2 size={18} />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
