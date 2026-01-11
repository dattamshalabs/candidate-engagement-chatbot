import { useQuery } from '@tanstack/react-query';
import { Clock, CheckCircle, XCircle, AlertCircle, Briefcase, Calendar, FileCheck } from 'lucide-react';
import { statusApi } from '../services/api';

const StatusBadge = ({ status }: { status: string }) => {
  const statusConfig: Record<string, { color: string; icon: React.ReactNode }> = {
    accepted: { color: 'bg-green-100 text-green-700', icon: <CheckCircle size={14} /> },
    offered: { color: 'bg-blue-100 text-blue-700', icon: <FileCheck size={14} /> },
    pending: { color: 'bg-yellow-100 text-yellow-700', icon: <Clock size={14} /> },
    rejected: { color: 'bg-red-100 text-red-700', icon: <XCircle size={14} /> },
    scheduled: { color: 'bg-purple-100 text-purple-700', icon: <Calendar size={14} /> },
    completed: { color: 'bg-gray-100 text-gray-700', icon: <CheckCircle size={14} /> },
  };

  const config = statusConfig[status.toLowerCase()] || {
    color: 'bg-gray-100 text-gray-700',
    icon: <AlertCircle size={14} />,
  };

  return (
    <span className={`inline-flex items-center gap-1 px-2 py-1 rounded-full text-xs font-medium ${config.color}`}>
      {config.icon}
      {status}
    </span>
  );
};

export default function Dashboard() {
  const { data: summary, isLoading } = useQuery({
    queryKey: ['statusSummary'],
    queryFn: async () => {
      const response = await statusApi.getSummary();
      return response.data;
    },
  });

  if (isLoading) {
    return (
      <div className="p-6">
        <div className="animate-pulse space-y-4">
          <div className="h-8 bg-gray-200 rounded w-1/4" />
          <div className="h-32 bg-gray-200 rounded" />
          <div className="h-32 bg-gray-200 rounded" />
        </div>
      </div>
    );
  }

  const candidate = summary?.candidate;
  const interviews = summary?.interviews || [];
  const offers = summary?.offers || [];

  return (
    <div className="p-6 max-w-4xl mx-auto">
      <h1 className="text-2xl font-bold text-gray-800 mb-6">Application Status</h1>

      {/* Current Status Card */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 mb-6">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-800">Current Status</h2>
          <StatusBadge status={candidate?.status || 'Unknown'} />
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <p className="text-sm text-gray-500">Email</p>
            <p className="font-medium text-gray-800">{candidate?.email || '-'}</p>
          </div>
          <div>
            <p className="text-sm text-gray-500">Current Stage</p>
            <p className="font-medium text-gray-800">{candidate?.stage || '-'}</p>
          </div>
        </div>
      </div>

      {/* Interviews */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 mb-6">
        <div className="flex items-center gap-2 mb-4">
          <Calendar className="text-blue-600" size={20} />
          <h2 className="text-lg font-semibold text-gray-800">Interviews</h2>
        </div>

        {interviews.length === 0 ? (
          <p className="text-gray-500 text-center py-4">No interviews scheduled</p>
        ) : (
          <div className="space-y-3">
            {interviews.map((interview: { jobid: string; date: string; status: string; feedback?: string }, idx: number) => (
              <div
                key={idx}
                className="flex items-center justify-between py-3 border-b border-gray-100 last:border-0"
              >
                <div className="flex items-center gap-3">
                  <Briefcase size={18} className="text-gray-400" />
                  <div>
                    <p className="font-medium text-gray-800">Job: {interview.jobid}</p>
                    <p className="text-sm text-gray-500">
                      {interview.date
                        ? new Date(interview.date).toLocaleDateString('en-US', {
                            weekday: 'long',
                            year: 'numeric',
                            month: 'long',
                            day: 'numeric',
                          })
                        : 'Date TBD'}
                    </p>
                  </div>
                </div>
                <StatusBadge status={interview.status} />
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Offers */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
        <div className="flex items-center gap-2 mb-4">
          <FileCheck className="text-green-600" size={20} />
          <h2 className="text-lg font-semibold text-gray-800">Offers</h2>
        </div>

        {offers.length === 0 ? (
          <p className="text-gray-500 text-center py-4">No offers yet</p>
        ) : (
          <div className="space-y-3">
            {offers.map((offer: { jobid: string; offer_date: string; offer_status: string; acceptance_status: string }, idx: number) => (
              <div
                key={idx}
                className="flex items-center justify-between py-3 border-b border-gray-100 last:border-0"
              >
                <div className="flex items-center gap-3">
                  <Briefcase size={18} className="text-gray-400" />
                  <div>
                    <p className="font-medium text-gray-800">Job: {offer.jobid}</p>
                    <p className="text-sm text-gray-500">
                      Offered: {offer.offer_date
                        ? new Date(offer.offer_date).toLocaleDateString()
                        : '-'}
                    </p>
                  </div>
                </div>
                <div className="flex gap-2">
                  <StatusBadge status={offer.offer_status} />
                  <StatusBadge status={offer.acceptance_status} />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
