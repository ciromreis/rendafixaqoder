import React, { useState, useEffect, useMemo } from 'react';
import {
  LineChart,
  Line,
  AreaChart,
  Area,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  ReferenceLine,
} from 'recharts';
import { format, parseISO, differenceInDays } from 'date-fns';
import { ptBR } from 'date-fns/locale';
import {
  TrendingUp,
  TrendingDown,
  DollarSign,
  Calendar,
  PieChart as PieChartIcon,
  BarChart3,
  Activity,
  Target,
  AlertTriangle,
  Info,
} from 'lucide-react';

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from '@/components/ui/tabs';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Progress } from '@/components/ui/progress';
import { Alert, AlertDescription } from '@/components/ui/alert';

// Types
interface Investment {
  id: string;
  asset_type_name: string;
  invested_amount: number;
  net_return: number;
  gross_return: number;
  annualized_return: number;
  investment_date: string;
  maturity_date: string;
  days_to_maturity: number;
  tax_regime: 'regressive_ir' | 'tax_free' | 'exempt';
  issuer_name?: string;
}

interface PortfolioMetrics {
  total_invested: number;
  total_net_return: number;
  total_gross_return: number;
  weighted_avg_return: number;
  portfolio_volatility: number;
  best_performer: Investment;
  worst_performer: Investment;
}

interface TimeSeriesData {
  date: string;
  portfolio_value: number;
  selic_benchmark: number;
  cdi_benchmark: number;
  inflation_adjusted: number;
}

interface AdvancedInvestmentDashboardProps {
  investments: Investment[];
  portfolioMetrics: PortfolioMetrics;
  timeSeriesData: TimeSeriesData[];
  marketData: {
    selic: number;
    cdi: number;
    ipca12m: number;
  };
  onInvestmentSelect?: (investment: Investment) => void;
  onScenarioAnalysis?: () => void;
}

// Color schemes
const ASSET_COLORS = {
  'CDB': '#3B82F6',
  'LCI': '#10B981', 
  'LCA': '#059669',
  'Tesouro SELIC': '#F59E0B',
  'Tesouro IPCA+': '#8B5CF6',
  'Tesouro Prefixado': '#EF4444',
  'Debênture': '#EC4899',
  'Debênture Incentivada': '#6366F1',
  'CRI': '#06B6D4',
  'CRA': '#84CC16',
  'Poupança': '#22C55E',
};

const PERFORMANCE_COLORS = ['#22C55E', '#EAB308', '#EF4444'];

export function AdvancedInvestmentDashboard({
  investments,
  portfolioMetrics,
  timeSeriesData,
  marketData,
  onInvestmentSelect,
  onScenarioAnalysis,
}: AdvancedInvestmentDashboardProps) {
  const [selectedPeriod, setSelectedPeriod] = useState('12M');
  const [selectedMetric, setSelectedMetric] = useState('net_return');
  const [comparisonMode, setComparisonMode] = useState('absolute');

  // Calculations
  const assetAllocation = useMemo(() => {
    const allocation = investments.reduce((acc, inv) => {
      const existing = acc.find(item => item.asset_type === inv.asset_type_name);
      if (existing) {
        existing.value += inv.invested_amount;
        existing.count += 1;
      } else {
        acc.push({
          asset_type: inv.asset_type_name,
          value: inv.invested_amount,
          count: 1,
          percentage: 0,
        });
      }
      return acc;
    }, [] as Array<{asset_type: string; value: number; count: number; percentage: number}>);

    const total = allocation.reduce((sum, item) => sum + item.value, 0);
    return allocation.map(item => ({
      ...item,
      percentage: (item.value / total) * 100,
    }));
  }, [investments]);

  const maturityDistribution = useMemo(() => {
    const buckets = [
      { name: '< 6m', min: 0, max: 180, count: 0, value: 0 },
      { name: '6m-1a', min: 180, max: 365, count: 0, value: 0 },
      { name: '1a-2a', min: 365, max: 730, count: 0, value: 0 },
      { name: '2a-5a', min: 730, max: 1825, count: 0, value: 0 },
      { name: '> 5a', min: 1825, max: Infinity, count: 0, value: 0 },
    ];

    investments.forEach(inv => {
      const bucket = buckets.find(b => inv.days_to_maturity >= b.min && inv.days_to_maturity < b.max);
      if (bucket) {
        bucket.count += 1;
        bucket.value += inv.invested_amount;
      }
    });

    return buckets.filter(b => b.count > 0);
  }, [investments]);

  const riskReturnData = useMemo(() => {
    return investments.map(inv => ({
      name: inv.asset_type_name,
      return: inv.annualized_return * 100,
      risk: Math.abs(inv.annualized_return - portfolioMetrics.weighted_avg_return) * 100,
      amount: inv.invested_amount,
      id: inv.id,
    }));
  }, [investments, portfolioMetrics.weighted_avg_return]);

  const performanceComparison = useMemo(() => {
    return investments.map(inv => {
      const investmentDays = differenceInDays(new Date(inv.maturity_date), new Date(inv.investment_date));
      const selicReturn = inv.invested_amount * Math.pow(1 + marketData.selic / 100, investmentDays / 365);
      const cdiReturn = inv.invested_amount * Math.pow(1 + marketData.cdi / 100, investmentDays / 365);
      
      return {
        name: `${inv.asset_type_name} (${inv.id.slice(0, 8)})`,
        investment: inv.net_return,
        selic: selicReturn,
        cdi: cdiReturn,
        outperformance: ((inv.net_return / selicReturn - 1) * 100),
      };
    });
  }, [investments, marketData]);

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('pt-BR', {
      style: 'currency',
      currency: 'BRL',
      minimumFractionDigits: 0,
      maximumFractionDigits: 0,
    }).format(value);
  };

  const formatPercentage = (value: number, decimals = 2) => {
    return new Intl.NumberFormat('pt-BR', {
      style: 'percent',
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    }).format(value / 100);
  };

  const CustomTooltip = ({ active, payload, label }: any) => {
    if (active && payload && payload.length) {
      return (
        <div className="bg-white p-3 border rounded-lg shadow-lg">
          <p className="font-medium">{label}</p>
          {payload.map((entry: any, index: number) => (
            <p key={index} style={{ color: entry.color }}>
              {entry.dataKey}: {
                entry.dataKey.includes('return') || entry.dataKey.includes('value') 
                  ? formatCurrency(entry.value)
                  : entry.value
              }
            </p>
          ))}
        </div>
      );
    }
    return null;
  };

  return (
    <div className="space-y-6">
      {/* Key Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Card>
          <CardContent className="p-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-600">Valor Total</p>
                <p className="text-2xl font-bold">{formatCurrency(portfolioMetrics.total_invested)}</p>
              </div>
              <DollarSign className="h-8 w-8 text-blue-600" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-600">Retorno Líquido</p>
                <p className="text-2xl font-bold text-green-600">
                  {formatCurrency(portfolioMetrics.total_net_return)}
                </p>
              </div>
              {portfolioMetrics.total_net_return > portfolioMetrics.total_invested ? (
                <TrendingUp className="h-8 w-8 text-green-600" />
              ) : (
                <TrendingDown className="h-8 w-8 text-red-600" />
              )}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-600">Retorno Médio</p>
                <p className="text-2xl font-bold">
                  {formatPercentage(portfolioMetrics.weighted_avg_return)}
                </p>
              </div>
              <Target className="h-8 w-8 text-purple-600" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-600">Volatilidade</p>
                <p className="text-2xl font-bold">
                  {formatPercentage(portfolioMetrics.portfolio_volatility)}
                </p>
              </div>
              <Activity className="h-8 w-8 text-orange-600" />
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Main Dashboard */}
      <Tabs defaultValue="overview" className="space-y-4">
        <TabsList className="grid w-full grid-cols-5">
          <TabsTrigger value="overview">Visão Geral</TabsTrigger>
          <TabsTrigger value="performance">Performance</TabsTrigger>
          <TabsTrigger value="allocation">Alocação</TabsTrigger>
          <TabsTrigger value="risk">Risco & Retorno</TabsTrigger>
          <TabsTrigger value="comparison">Comparação</TabsTrigger>
        </TabsList>

        {/* Overview Tab */}
        <TabsContent value="overview" className="space-y-4">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Portfolio Performance Over Time */}
            <Card>
              <CardHeader>
                <CardTitle>Evolução do Portfólio</CardTitle>
                <CardDescription>
                  Valor do portfólio vs. benchmarks de mercado
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ResponsiveContainer width="100%" height={300}>
                  <LineChart data={timeSeriesData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis 
                      dataKey="date" 
                      tickFormatter={(value) => format(parseISO(value), 'MMM/yy', { locale: ptBR })}
                    />
                    <YAxis tickFormatter={formatCurrency} />
                    <Tooltip content={<CustomTooltip />} />
                    <Legend />
                    <Line 
                      type="monotone" 
                      dataKey="portfolio_value" 
                      stroke="#3B82F6" 
                      strokeWidth={3}
                      name="Portfólio"
                    />
                    <Line 
                      type="monotone" 
                      dataKey="selic_benchmark" 
                      stroke="#F59E0B" 
                      strokeDasharray="5 5"
                      name="SELIC"
                    />
                    <Line 
                      type="monotone" 
                      dataKey="cdi_benchmark" 
                      stroke="#10B981" 
                      strokeDasharray="5 5"
                      name="CDI"
                    />
                  </LineChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            {/* Top and Bottom Performers */}
            <Card>
              <CardHeader>
                <CardTitle>Melhores e Piores Performances</CardTitle>
                <CardDescription>
                  Investimentos com maior e menor retorno
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {/* Best Performer */}
                <div className="flex items-center justify-between p-3 bg-green-50 rounded-lg">
                  <div>
                    <p className="font-medium text-green-900">Melhor Performance</p>
                    <p className="text-sm text-green-700">
                      {portfolioMetrics.best_performer.asset_type_name}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="font-bold text-green-900">
                      {formatPercentage(portfolioMetrics.best_performer.annualized_return)}
                    </p>
                    <p className="text-xs text-green-700">
                      {formatCurrency(portfolioMetrics.best_performer.net_return)}
                    </p>
                  </div>
                </div>

                {/* Worst Performer */}
                <div className="flex items-center justify-between p-3 bg-red-50 rounded-lg">
                  <div>
                    <p className="font-medium text-red-900">Pior Performance</p>
                    <p className="text-sm text-red-700">
                      {portfolioMetrics.worst_performer.asset_type_name}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="font-bold text-red-900">
                      {formatPercentage(portfolioMetrics.worst_performer.annualized_return)}
                    </p>
                    <p className="text-xs text-red-700">
                      {formatCurrency(portfolioMetrics.worst_performer.net_return)}
                    </p>
                  </div>
                </div>

                {/* Scenario Analysis Button */}
                <Button 
                  className="w-full" 
                  variant="outline"
                  onClick={onScenarioAnalysis}
                >
                  <Activity className="h-4 w-4 mr-2" />
                  Análise de Cenários
                </Button>
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        {/* Performance Tab */}
        <TabsContent value="performance" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Comparação de Performance vs. Benchmarks</CardTitle>
              <CardDescription>
                Retorno dos investimentos comparado aos benchmarks de mercado
              </CardDescription>
            </CardHeader>
            <CardContent>
              <ResponsiveContainer width="100%" height={400}>
                <BarChart data={performanceComparison}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis 
                    dataKey="name" 
                    angle={-45}
                    textAnchor="end"
                    height={100}
                  />
                  <YAxis tickFormatter={formatCurrency} />
                  <Tooltip content={<CustomTooltip />} />
                  <Legend />
                  <Bar dataKey="investment" fill="#3B82F6" name="Investimento" />
                  <Bar dataKey="selic" fill="#F59E0B" name="SELIC" />
                  <Bar dataKey="cdi" fill="#10B981" name="CDI" />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </TabsContent>

        {/* Allocation Tab */}
        <TabsContent value="allocation" className="space-y-4">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Asset Allocation Pie Chart */}
            <Card>
              <CardHeader>
                <CardTitle>Alocação por Tipo de Ativo</CardTitle>
                <CardDescription>
                  Distribuição do portfólio por categoria de investimento
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ResponsiveContainer width="100%" height={300}>
                  <PieChart>
                    <Pie
                      data={assetAllocation}
                      cx="50%"
                      cy="50%"
                      labelLine={false}
                      label={({ name, percentage }) => `${name} (${percentage.toFixed(1)}%)`}
                      outerRadius={80}
                      fill="#8884d8"
                      dataKey="value"
                    >
                      {assetAllocation.map((entry, index) => (
                        <Cell 
                          key={`cell-${index}`} 
                          fill={ASSET_COLORS[entry.asset_type as keyof typeof ASSET_COLORS] || '#8884d8'} 
                        />
                      ))}
                    </Pie>
                    <Tooltip formatter={(value) => formatCurrency(value as number)} />
                  </PieChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            {/* Maturity Distribution */}
            <Card>
              <CardHeader>
                <CardTitle>Distribuição por Vencimento</CardTitle>
                <CardDescription>
                  Concentração de vencimentos do portfólio
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ResponsiveContainer width="100%" height={300}>
                  <BarChart data={maturityDistribution}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="name" />
                    <YAxis yAxisId="left" orientation="left" tickFormatter={formatCurrency} />
                    <YAxis yAxisId="right" orientation="right" />
                    <Tooltip content={<CustomTooltip />} />
                    <Legend />
                    <Bar 
                      yAxisId="left"
                      dataKey="value" 
                      fill="#3B82F6" 
                      name="Valor (R$)"
                    />
                    <Bar 
                      yAxisId="right"
                      dataKey="count" 
                      fill="#F59E0B" 
                      name="Quantidade"
                    />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        {/* Risk & Return Tab */}
        <TabsContent value="risk" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Matriz Risco vs. Retorno</CardTitle>
              <CardDescription>
                Posicionamento dos investimentos na matriz risco-retorno
              </CardDescription>
            </CardHeader>
            <CardContent>
              <ResponsiveContainer width="100%" height={400}>
                <ScatterChart data={riskReturnData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis 
                    type="number" 
                    dataKey="risk" 
                    name="Risco (%)"
                    tickFormatter={(value) => `${value.toFixed(1)}%`}
                  />
                  <YAxis 
                    type="number" 
                    dataKey="return" 
                    name="Retorno (%)"
                    tickFormatter={(value) => `${value.toFixed(1)}%`}
                  />
                  <Tooltip 
                    cursor={{ strokeDasharray: '3 3' }}
                    content={({ active, payload }) => {
                      if (active && payload && payload[0]) {
                        const data = payload[0].payload;
                        return (
                          <div className="bg-white p-3 border rounded-lg shadow-lg">
                            <p className="font-medium">{data.name}</p>
                            <p>Retorno: {data.return.toFixed(2)}%</p>
                            <p>Risco: {data.risk.toFixed(2)}%</p>
                            <p>Valor: {formatCurrency(data.amount)}</p>
                          </div>
                        );
                      }
                      return null;
                    }}
                  />
                  <Scatter 
                    dataKey="amount" 
                    fill="#3B82F6"
                    onClick={(data) => {
                      const investment = investments.find(inv => inv.id === data.id);
                      if (investment && onInvestmentSelect) {
                        onInvestmentSelect(investment);
                      }
                    }}
                  />
                  <ReferenceLine 
                    x={portfolioMetrics.portfolio_volatility * 100} 
                    stroke="#EF4444" 
                    strokeDasharray="5 5"
                    label="Risco Portfólio"
                  />
                  <ReferenceLine 
                    y={portfolioMetrics.weighted_avg_return * 100} 
                    stroke="#10B981" 
                    strokeDasharray="5 5"
                    label="Retorno Portfólio"
                  />
                </ScatterChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </TabsContent>

        {/* Comparison Tab */}
        <TabsContent value="comparison" className="space-y-4">
          <div className="space-y-6">
            {/* Controls */}
            <div className="flex space-x-4">
              <Select value={selectedMetric} onValueChange={setSelectedMetric}>
                <SelectTrigger className="w-48">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="net_return">Retorno Líquido</SelectItem>
                  <SelectItem value="gross_return">Retorno Bruto</SelectItem>
                  <SelectItem value="annualized_return">Retorno Anualizado</SelectItem>
                </SelectContent>
              </Select>

              <Select value={comparisonMode} onValueChange={setComparisonMode}>
                <SelectTrigger className="w-48">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="absolute">Valores Absolutos</SelectItem>
                  <SelectItem value="relative">Valores Relativos</SelectItem>
                </SelectContent>
              </Select>
            </div>

            {/* Comparison Table */}
            <Card>
              <CardHeader>
                <CardTitle>Comparação Detalhada de Investimentos</CardTitle>
                <CardDescription>
                  Análise comparativa de todos os investimentos do portfólio
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b">
                        <th className="text-left p-2">Investimento</th>
                        <th className="text-right p-2">Valor Investido</th>
                        <th className="text-right p-2">Retorno Bruto</th>
                        <th className="text-right p-2">Retorno Líquido</th>
                        <th className="text-right p-2">Retorno %</th>
                        <th className="text-right p-2">Dias p/ Vencimento</th>
                        <th className="text-center p-2">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {investments.map((investment) => (
                        <tr 
                          key={investment.id} 
                          className="border-b hover:bg-gray-50 cursor-pointer"
                          onClick={() => onInvestmentSelect?.(investment)}
                        >
                          <td className="p-2">
                            <div>
                              <p className="font-medium">{investment.asset_type_name}</p>
                              <p className="text-xs text-gray-500">{investment.issuer_name}</p>
                            </div>
                          </td>
                          <td className="text-right p-2">{formatCurrency(investment.invested_amount)}</td>
                          <td className="text-right p-2">{formatCurrency(investment.gross_return)}</td>
                          <td className="text-right p-2">{formatCurrency(investment.net_return)}</td>
                          <td className="text-right p-2">
                            <span className={investment.annualized_return > 0 ? 'text-green-600' : 'text-red-600'}>
                              {formatPercentage(investment.annualized_return)}
                            </span>
                          </td>
                          <td className="text-right p-2">{investment.days_to_maturity}</td>
                          <td className="text-center p-2">
                            <Badge 
                              variant={investment.tax_regime === 'tax_free' ? 'default' : 'secondary'}
                              className="text-xs"
                            >
                              {investment.tax_regime === 'tax_free' ? 'Isento' : 'Tributado'}
                            </Badge>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          </div>
        </TabsContent>
      </Tabs>

      {/* Risk Alert */}
      {portfolioMetrics.portfolio_volatility > 0.15 && (
        <Alert className="border-orange-200 bg-orange-50">
          <AlertTriangle className="h-4 w-4" />
          <AlertDescription>
            <strong>Alta Volatilidade:</strong> Seu portfólio apresenta volatilidade de {formatPercentage(portfolioMetrics.portfolio_volatility)}, 
            considerada alta para renda fixa. Considere diversificar com ativos de menor risco.
          </AlertDescription>
        </Alert>
      )}
    </div>
  );
}