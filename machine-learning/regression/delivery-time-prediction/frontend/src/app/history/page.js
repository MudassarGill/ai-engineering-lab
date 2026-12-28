import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import Button from "@/components/ui/Button";

export default function HistoryPage() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Prediction History</CardTitle>
        <Button href="/" variant="secondary" size="sm">
          Back to Dashboard
        </Button>
      </CardHeader>
      <CardContent>
        <p className="text-sm text-[#64748B]">
          Full prediction history, filtering, and pagination will be implemented in the next frontend stage.
        </p>
      </CardContent>
    </Card>
  );
}

