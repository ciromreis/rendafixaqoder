import { useState } from 'react';
import { useQuery, useMutation } from '@tanstack/react-query';
import axios from 'axios';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer
} from 'recharts';
import { Button } from './ui/button';
import { useToast } from './ui/use-toast';
import InvestmentForm from './InvestmentForm';

interface Investment {
  id: string;
  investment_type: string;
  rate_type: string;
  invested_amount: number;
  investment_date: string;
  maturity_date: string;
  results: {
    gross_return: number;
    net_return: number;
    annualized_return: number;
    taxes: {
      iof: number;
      ir: number;
    };
  };
}

const InvestmentComparison = () => {
  const { toast } = useToast();
  const [investments, setInvestments] = useState<Investment[]>([]);

  const compareMutation = useMutation({
    mutationFn: async (data: Investment[]) => {
      const response = await axios.post('http://localhost:8000/api/v1/investments/compare', data);
      return response.data;
    },
    onSuccess: (data) => {
      setInvestments(data);
      toast({
        title: "Comparison Complete",
        description: "Investments have been compared successfully",
      });
    },
    onError: (error) => {
      toast({
        title: "Error",
        description: "Failed to compare investments",
        variant: "destructive",
      });
    },
  });

  const handleAddInvestment = (investment: Investment) => {
    setInvestments([...investments, investment]);
  };

  const handleCompare = () => {
    if (investments.length < 2) {
      toast({
        title: "Error",
        description: "Please add at least 2 investments to compare",
        variant: "destructive",
      });
      return;
    }
    compareMutation.mutate(investments);
  };

  const chartData = investments.map(inv => ({
    name: inv.investment_type,
    netReturn: inv.results.net_return,
    grossReturn: inv.results.gross_return,
    annualizedReturn: inv.results.annualized_return * 100,
  }));

  return (
    <div className="space-y-8">
      <div className="flex justify-between items-center">
        <h2 className="text-2xl font-display">Compare Investments</h2>
        <Button
          onClick={handleCompare}
          disabled={investments.length < 2 || compareMutation.isPending}
        >
          {compareMutation.isPending ? 'Comparing...' : 'Compare'}
        </Button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
        <div>
          <h3 className="text-xl font-display mb-4">Add Investment</h3>
          <InvestmentForm onSuccess={handleAddInvestment} />
        </div>

        <div>
          <h3 className="text-xl font-display mb-4">Comparison Results</h3>
          {investments.length > 0 ? (
            <div className="space-y-4">
              <div className="h-[400px]">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="name" />
                    <YAxis />
                    <Tooltip />
                    <Legend />
                    <Line
                      type="monotone"
                      dataKey="netReturn"
                      stroke="#001338"
                      name="Net Return"
                    />
                    <Line
                      type="monotone"
                      dataKey="grossReturn"
                      stroke="#C3C3C3"
                      name="Gross Return"
                    />
                    <Line
                      type="monotone"
                      dataKey="annualizedReturn"
                      stroke="#B3B3B3"
                      name="Annualized Return (%)"
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>

              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-gray-200">
                  <thead className="bg-gray-50">
                    <tr>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                        Investment
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                        Net Return
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                        Annualized
                      </th>
                    </tr>
                  </thead>
                  <tbody className="bg-white divide-y divide-gray-200">
                    {investments.map((inv) => (
                      <tr key={inv.id}>
                        <td className="px-6 py-4 whitespace-nowrap">
                          {inv.investment_type}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          {inv.results.net_return.toFixed(2)}
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          {(inv.results.annualized_return * 100).toFixed(2)}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : (
            <p className="text-gray-500">Add investments to see comparison results</p>
          )}
        </div>
      </div>
    </div>
  );
};

export default InvestmentComparison; 