import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import Button from "@/components/ui/Button";

export default function PredictPage() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Delivery Prediction</CardTitle>
        <Button href="/" variant="secondary" size="sm">
          Back to Dashboard
        </Button>
      </CardHeader>
      <CardContent>
        <p className="text-sm text-[#64748B]">
          The delivery duration prediction form will be implemented in the next frontend stage.
        </p>
      </CardContent>
    </Card>
  );
}

