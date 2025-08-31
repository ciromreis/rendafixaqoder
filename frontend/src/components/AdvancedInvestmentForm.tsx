import React, { useState, useEffect } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import * as z from 'zod';
import { format } from 'date-fns';
import { CalendarIcon, Calculator, InfoIcon } from 'lucide-react';

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import {
  Form,
  FormControl,
  FormDescription,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from '@/components/ui/form';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from '@/components/ui/popover';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Calendar } from '@/components/ui/calendar';
import { Badge } from '@/components/ui/badge';
import { Alert, AlertDescription } from '@/components/ui/alert';

// Validation Schema
const investmentSchema = z.object({
  asset_type_name: z.enum([
    'CDB', 'LCI', 'LCA', 'Tesouro SELIC', 'Tesouro IPCA+', 'Tesouro Prefixado',
    'Debênture', 'Debênture Incentivada', 'CRI', 'CRA', 'Poupança'
  ]),
  rate_type_name: z.enum(['Pré-Fixado', 'Pós-Fixado (CDI)', 'Pós-Fixado (SELIC)', 'IPCA+']),
  invested_amount: z.number().min(100).max(1000000000),
  investment_date: z.date(),
  maturity_date: z.date(),
  nominal_rate: z.number().min(0).max(100).optional(),
  reference_rate: z.number().min(0).max(500).optional(),
  additional_rate: z.number().min(0).max(50).optional(),
}).refine((data) => data.maturity_date > data.investment_date, {
  message: "Data de vencimento deve ser posterior à data de investimento",
  path: ["maturity_date"],
});

type InvestmentFormData = z.infer<typeof investmentSchema>;

// Asset configurations
const ASSET_CONFIGS = {
  'CDB': { description: 'Certificado de Depósito Bancário', taxRegime: 'IR Regressivo', rateTypes: ['Pré-Fixado', 'Pós-Fixado (CDI)'], minAmount: 1000 },
  'LCI': { description: 'Letra de Crédito Imobiliário', taxRegime: 'Isento', rateTypes: ['Pré-Fixado', 'Pós-Fixado (CDI)'], minAmount: 30000 },
  'LCA': { description: 'Letra de Crédito do Agronegócio', taxRegime: 'Isento', rateTypes: ['Pré-Fixado', 'Pós-Fixado (CDI)'], minAmount: 30000 },
  'Tesouro SELIC': { description: 'Título público indexado à SELIC', taxRegime: 'IR Regressivo', rateTypes: ['Pós-Fixado (SELIC)'], minAmount: 100 },
  'Tesouro IPCA+': { description: 'Título público IPCA + taxa fixa', taxRegime: 'IR Regressivo', rateTypes: ['IPCA+'], minAmount: 100 },
  'Tesouro Prefixado': { description: 'Título público taxa fixa', taxRegime: 'IR Regressivo', rateTypes: ['Pré-Fixado'], minAmount: 100 },
};

interface AdvancedInvestmentFormProps {
  onSubmit: (data: InvestmentFormData) => void;
  onAddToPortfolio?: (data: InvestmentFormData) => void;
  initialData?: Partial<InvestmentFormData>;
  isLoading?: boolean;
  marketData?: { selic: number; cdi: number; ipca12m: number; };
}

export function AdvancedInvestmentForm({
  onSubmit,
  onAddToPortfolio,
  initialData,
  isLoading = false,
  marketData = { selic: 11.75, cdi: 11.65, ipca12m: 4.25 }
}: AdvancedInvestmentFormProps) {
  const [selectedAssetType, setSelectedAssetType] = useState<string>('');
  const [selectedRateType, setSelectedRateType] = useState<string>('');
  const [estimatedReturn, setEstimatedReturn] = useState<number | null>(null);

  const form = useForm<InvestmentFormData>({
    resolver: zodResolver(investmentSchema),
    defaultValues: {
      invested_amount: 10000,
      investment_date: new Date(),
      maturity_date: new Date(Date.now() + 365 * 24 * 60 * 60 * 1000),
      ...initialData,
    },
  });

  const { watch, setValue } = form;
  const watchedValues = watch();

  // Calculate estimated return
  useEffect(() => {
    const { invested_amount, investment_date, maturity_date, rate_type_name, nominal_rate, reference_rate, additional_rate } = watchedValues;
    
    if (!invested_amount || !investment_date || !maturity_date || !rate_type_name) {
      setEstimatedReturn(null);
      return;
    }

    const days = Math.ceil((maturity_date.getTime() - investment_date.getTime()) / (1000 * 60 * 60 * 24));
    let annualRate = 0;

    switch (rate_type_name) {
      case 'Pré-Fixado':
        annualRate = (nominal_rate || 0) / 100;
        break;
      case 'Pós-Fixado (CDI)':
        annualRate = (marketData.cdi / 100) * ((reference_rate || 100) / 100);
        break;
      case 'Pós-Fixado (SELIC)':
        annualRate = (marketData.selic / 100) * ((reference_rate || 100) / 100);
        break;
      case 'IPCA+':
        annualRate = (marketData.ipca12m / 100) + ((additional_rate || 0) / 100);
        break;
      default:
        annualRate = 0;
    }

    const grossReturn = invested_amount * Math.pow(1 + annualRate, days / 365);
    setEstimatedReturn(grossReturn);
  }, [watchedValues, marketData]);

  const getCurrentConfig = () => {
    return selectedAssetType ? ASSET_CONFIGS[selectedAssetType as keyof typeof ASSET_CONFIGS] : null;
  };

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(value);
  };

  const formatPercentage = (value: number) => {
    return new Intl.NumberFormat('pt-BR', { style: 'percent', minimumFractionDigits: 2 }).format(value / 100);
  };

  const config = getCurrentConfig();

  return (
    <div className="w-full max-w-4xl mx-auto space-y-6">
      {/* Market Data Banner */}
      <Card className="bg-gradient-to-r from-blue-50 to-indigo-50 border-blue-200">
        <CardContent className="p-4">
          <div className="flex items-center space-x-6">
            <div className="text-sm font-medium text-blue-900">Taxas de Mercado:</div>
            <div className="flex space-x-4">
              <span className="text-sm">SELIC: <strong>{formatPercentage(marketData.selic)}</strong></span>
              <span className="text-sm">CDI: <strong>{formatPercentage(marketData.cdi)}</strong></span>
              <span className="text-sm">IPCA 12m: <strong>{formatPercentage(marketData.ipca12m)}</strong></span>
            </div>
          </div>
        </CardContent>
      </Card>

      <Form {...form}>
        <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center space-x-2">
                <Calculator className="h-5 w-5" />
                <span>Dados do Investimento</span>
              </CardTitle>
              <CardDescription>Insira os detalhes do seu investimento em renda fixa</CardDescription>
            </CardHeader>
            
            <CardContent className="space-y-6">
              {/* Asset Type and Rate Type */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <FormField
                  control={form.control}
                  name="asset_type_name"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Tipo de Investimento</FormLabel>
                      <Select
                        onValueChange={(value) => {
                          field.onChange(value);
                          setSelectedAssetType(value);
                        }}
                        defaultValue={field.value}
                      >
                        <FormControl>
                          <SelectTrigger>
                            <SelectValue placeholder="Selecione o tipo" />
                          </SelectTrigger>
                        </FormControl>
                        <SelectContent>
                          {Object.entries(ASSET_CONFIGS).map(([key, config]) => (
                            <SelectItem key={key} value={key}>
                              <div className="flex items-center space-x-2">
                                <span>{key}</span>
                                <Badge variant="secondary" className="text-xs">
                                  {config.taxRegime}
                                </Badge>
                              </div>
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                      <FormMessage />
                      {config && (
                        <FormDescription>
                          {config.description} • Mín: {formatCurrency(config.minAmount)}
                        </FormDescription>
                      )}
                    </FormItem>
                  )}
                />

                <FormField
                  control={form.control}
                  name="rate_type_name"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Tipo de Taxa</FormLabel>
                      <Select
                        onValueChange={(value) => {
                          field.onChange(value);
                          setSelectedRateType(value);
                        }}
                        defaultValue={field.value}
                        disabled={!selectedAssetType}
                      >
                        <FormControl>
                          <SelectTrigger>
                            <SelectValue placeholder="Selecione a taxa" />
                          </SelectTrigger>
                        </FormControl>
                        <SelectContent>
                          {config?.rateTypes.map((rateType) => (
                            <SelectItem key={rateType} value={rateType}>
                              {rateType}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                      <FormMessage />
                    </FormItem>
                  )}
                />
              </div>

              {/* Amount and Dates */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <FormField
                  control={form.control}
                  name="invested_amount"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Valor Investido</FormLabel>
                      <FormControl>
                        <div className="relative">
                          <span className="absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-500">R$</span>
                          <Input
                            type="number"
                            placeholder="10.000"
                            className="pl-10"
                            {...field}
                            onChange={(e) => field.onChange(parseFloat(e.target.value) || 0)}
                          />
                        </div>
                      </FormControl>
                      <FormMessage />
                    </FormItem>
                  )}
                />

                <FormField
                  control={form.control}
                  name="investment_date"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Data de Investimento</FormLabel>
                      <Popover>
                        <PopoverTrigger asChild>
                          <FormControl>
                            <Button variant="outline" className="w-full justify-start text-left font-normal">
                              {field.value ? format(field.value, "dd/MM/yyyy") : "Selecione"}
                              <CalendarIcon className="ml-auto h-4 w-4" />
                            </Button>
                          </FormControl>
                        </PopoverTrigger>
                        <PopoverContent className="w-auto p-0">
                          <Calendar
                            mode="single"
                            selected={field.value}
                            onSelect={field.onChange}
                            disabled={(date) => date > new Date()}
                          />
                        </PopoverContent>
                      </Popover>
                      <FormMessage />
                    </FormItem>
                  )}
                />

                <FormField
                  control={form.control}
                  name="maturity_date"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel>Data de Vencimento</FormLabel>
                      <Popover>
                        <PopoverTrigger asChild>
                          <FormControl>
                            <Button variant="outline" className="w-full justify-start text-left font-normal">
                              {field.value ? format(field.value, "dd/MM/yyyy") : "Selecione"}
                              <CalendarIcon className="ml-auto h-4 w-4" />
                            </Button>
                          </FormControl>
                        </PopoverTrigger>
                        <PopoverContent className="w-auto p-0">
                          <Calendar
                            mode="single"
                            selected={field.value}
                            onSelect={field.onChange}
                            disabled={(date) => date < new Date()}
                          />
                        </PopoverContent>
                      </Popover>
                      <FormMessage />
                    </FormItem>
                  )}
                />
              </div>

              {/* Rate Parameters */}
              {selectedRateType && (
                <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                  {selectedRateType === 'Pré-Fixado' && (
                    <FormField
                      control={form.control}
                      name="nominal_rate"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel>Taxa Nominal Anual (%)</FormLabel>
                          <FormControl>
                            <Input
                              type="number"
                              step="0.01"
                              placeholder="12.50"
                              {...field}
                              onChange={(e) => field.onChange(parseFloat(e.target.value) || undefined)}
                            />
                          </FormControl>
                          <FormMessage />
                        </FormItem>
                      )}
                    />
                  )}

                  {(selectedRateType === 'Pós-Fixado (CDI)' || selectedRateType === 'Pós-Fixado (SELIC)') && (
                    <FormField
                      control={form.control}
                      name="reference_rate"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel>Percentual ({selectedRateType.includes('CDI') ? 'CDI' : 'SELIC'}) (%)</FormLabel>
                          <FormControl>
                            <Input
                              type="number"
                              step="0.01"
                              placeholder="105.00"
                              {...field}
                              onChange={(e) => field.onChange(parseFloat(e.target.value) || undefined)}
                            />
                          </FormControl>
                          <FormMessage />
                        </FormItem>
                      )}
                    />
                  )}

                  {selectedRateType === 'IPCA+' && (
                    <FormField
                      control={form.control}
                      name="additional_rate"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel>Taxa Adicional (% a.a.)</FormLabel>
                          <FormControl>
                            <Input
                              type="number"
                              step="0.01"
                              placeholder="5.50"
                              {...field}
                              onChange={(e) => field.onChange(parseFloat(e.target.value) || undefined)}
                            />
                          </FormControl>
                          <FormMessage />
                        </FormItem>
                      )}
                    />
                  )}
                </div>
              )}

              {/* Estimated Return */}
              {estimatedReturn && (
                <Alert className="bg-green-50 border-green-200">
                  <InfoIcon className="h-4 w-4" />
                  <AlertDescription>
                    <div className="flex justify-between">
                      <span>Retorno Estimado (Bruto): <strong>{formatCurrency(estimatedReturn)}</strong></span>
                      <span>Ganho: {formatCurrency(estimatedReturn - watchedValues.invested_amount)}</span>
                    </div>
                    <div className="text-xs text-gray-500 mt-1">* Não considera impostos e taxas</div>
                  </AlertDescription>
                </Alert>
              )}

              {/* Action Buttons */}
              <div className="flex space-x-4">
                <Button type="submit" disabled={isLoading} className="flex-1">
                  {isLoading ? 'Calculando...' : 'Calcular Retorno'}
                </Button>
                {onAddToPortfolio && (
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => {
                      const data = form.getValues();
                      onAddToPortfolio(data);
                      form.reset();
                      setEstimatedReturn(null);
                    }}
                  >
                    Adicionar ao Portfólio
                  </Button>
                )}
              </div>
            </CardContent>
          </Card>
        </form>
      </Form>
    </div>
  );
}