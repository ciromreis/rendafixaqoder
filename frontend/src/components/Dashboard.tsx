import { useQuery } from '@tanstack/react-query';
import axios from 'axios';
import { Link } from 'react-router-dom';
import { Plus, BarChart2 } from 'lucide-react';
import { Button } from './ui/button';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from './ui/card';

interface DashboardStats {
  total_investments: number;
  total_amount: number;
  average_return: number;
  best_performing: {
    type: string;
    return: number;
  };
}

const Dashboard = () => {
  const { data: stats, isLoading } = useQuery<DashboardStats>({
    queryKey: ['dashboardStats'],
    queryFn: async () => {
      const response = await axios.get('http://localhost:8000/api/v1/investments/stats');
      return response.data;
    },
  });

  if (isLoading) {
    return <div>Loading...</div>;
  }

  return (
    <div className="space-y-8">
      <div className="flex justify-between items-center">
        <h2 className="text-2xl font-display">Dashboard</h2>
        <div className="flex space-x-4">
          <Link to="/new">
            <Button>
              <Plus className="w-4 h-4 mr-2" />
              New Investment
            </Button>
          </Link>
          <Link to="/compare">
            <Button variant="outline">
              <BarChart2 className="w-4 h-4 mr-2" />
              Compare
            </Button>
          </Link>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card>
          <CardHeader>
            <CardTitle>Total Investments</CardTitle>
            <CardDescription>Number of investments</CardDescription>
          </CardHeader>
          <CardContent>
            <p className="text-3xl font-bold">{stats?.total_investments || 0}</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Total Amount</CardTitle>
            <CardDescription>Total invested amount</CardDescription>
          </CardHeader>
          <CardContent>
            <p className="text-3xl font-bold">
              R$ {stats?.total_amount.toLocaleString('pt-BR', { minimumFractionDigits: 2 }) || '0.00'}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Average Return</CardTitle>
            <CardDescription>Average annualized return</CardDescription>
          </CardHeader>
          <CardContent>
            <p className="text-3xl font-bold">
              {(stats?.average_return * 100 || 0).toFixed(2)}%
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Best Performing</CardTitle>
            <CardDescription>Highest return investment</CardDescription>
          </CardHeader>
          <CardContent>
            <p className="text-xl font-bold">{stats?.best_performing.type || '-'}</p>
            <p className="text-2xl text-green-600">
              {(stats?.best_performing.return * 100 || 0).toFixed(2)}%
            </p>
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <Card>
          <CardHeader>
            <CardTitle>Investment Distribution</CardTitle>
            <CardDescription>By investment type</CardDescription>
          </CardHeader>
          <CardContent>
            {/* Add pie chart here */}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Return Timeline</CardTitle>
            <CardDescription>Historical returns</CardDescription>
          </CardHeader>
          <CardContent>
            {/* Add line chart here */}
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

export default Dashboard; 