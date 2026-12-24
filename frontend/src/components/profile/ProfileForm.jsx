import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, Plus, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useFieldArray, useForm } from "react-hook-form";
import { z } from "zod";

import { profileApi } from "@/api/endpoints";
import { Button, Card, Input, Textarea } from "@/components/ui/ui";

// The schema allows 6; the Admin's "Maximum importance levels" setting may lower it.
const MAX_LEVELS = 6;


const text = z
  .string()
  .min(20, "Write at least 20 characters")
  .max(600, "Maximum 600 characters");

const makeSchema = (maxLevels) => z
  .object({
    general_context: z.string().max(1000).nullable().optional(),
    positive_desc: text,
    negative_desc: text,
    neutral_desc: text,
    levels: z
      .array(
        z.object({
          name: z.string().min(1, "Name needed").max(40),
          description: text,
          color: z.string().regex(/^#[0-9A-Fa-f]{6}$/),
          notify: z.boolean(),
          is_default: z.boolean(),
        }),
      )
      .min(2, "At least 2 levels")
      .max(maxLevels, `Maximum ${maxLevels} levels`),
  })
  .refine(
    (values) =>
      new Set(
        values.levels.map((level) => level.name.trim().toLowerCase()),
      ).size === values.levels.length,
    {
      message: "Level names must be different",
      path: ["levels"],
    },
  );

const NEW_LEVEL = {
  name: "",
  description: "",
  color: "#9ca3af",
  notify: false,
  is_default: false,
};

function collectErrorMessages(errors, prefix = "") {
  const messages = [];
  for (const [key, value] of Object.entries(errors || {})) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (value && typeof value.message === "string") {
      messages.push(`${path}: ${value.message}`);
    } else if (value && typeof value === "object") {
      messages.push(...collectErrorMessages(value, path));
    }
  }
  return messages;
}

function firstErrorPath(errors, prefix = "") {
  for (const [key, value] of Object.entries(errors || {})) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (value && typeof value.message === "string") return path;
    if (value && typeof value === "object") {
      const nested = firstErrorPath(value, path);
      if (nested) return nested;
    }
  }
  return null;
}


export default function ProfileForm({
  defaultValues,
  onSubmit,
  submitLabel = "Save",
  busy,
  readOnly,
}) {
  const [validationMessage, setValidationMessage] = useState("");
  const limitsQuery = useQuery({
    queryKey: ["profile-limits"],
    queryFn: async () => (await profileApi.limits()).data,
    enabled: !readOnly,
  });
  const maxLevels = limitsQuery.data?.max_importance_levels ?? MAX_LEVELS;
  // useForm keeps its first resolver, so read the newest schema through a ref.
  const schemaRef = useRef(makeSchema(maxLevels));
  schemaRef.current = makeSchema(maxLevels);
  const {
    register,
    control,
    handleSubmit,
    reset,
    setValue,
    setFocus,
    watch,
    formState: { errors },
  } = useForm({
    resolver: (values, context, options) =>
      zodResolver(schemaRef.current)(values, context, options),
    defaultValues,
  });

  const { fields, append, remove, move } = useFieldArray({
    control,
    name: "levels",
  });

  useEffect(() => {
    if (defaultValues) reset(defaultValues);
  }, [defaultValues, reset]);

  const levels = watch("levels") || [];

  const setDefault = (selectedIndex) => {
    levels.forEach((_, index) => {
      setValue(`levels.${index}.is_default`, index === selectedIndex);
    });
  };

  const submit = (values) => {
    setValidationMessage("");
    return onSubmit({
      ...values,
      levels: values.levels.map((level) => ({
        ...level,
        name: level.name.trim(),
      })),
    });
  };

  const handleInvalid = (invalid) => {
    let path = firstErrorPath(invalid);
    if (path === "levels" || path === "levels.root") path = "levels.0.name";
    if (path) setFocus(path);
    const messages = collectErrorMessages(invalid);
    setValidationMessage(
      messages.length
        ? `Please fix: ${messages.join("; ")}`
        : "Please fix the fields marked in red. Descriptions need 20–600 characters, and importance level names must be unique.",
    );
  };

  return (
    <form onSubmit={handleSubmit(submit, handleInvalid)} className="space-y-6">
      <fieldset disabled={readOnly} className="space-y-6">
        <Card className="space-y-4">
          <div>
            <h3 className="font-medium">About your company</h3>
            <p className="text-sm text-muted">
              Tell the AI who you are and what matters to you. It reads this
              before every mail.
            </p>
          </div>

          <Textarea
            label="Company context"
            placeholder="We are a software company. Most mails are from business customers..."
            {...register("general_context")}
            error={errors.general_context?.message}
          />
        </Card>

        <Card className="space-y-4">
          <div>
            <h3 className="font-medium">
              What do Positive, Negative and Neutral mean for you?
            </h3>
            <p className="text-sm text-muted">
              Write in your own words and give examples. The AI follows your
              definitions.
            </p>
          </div>

          <Textarea
            label="Positive"
            {...register("positive_desc")}
            error={errors.positive_desc?.message}
          />
          <Textarea
            label="Negative"
            {...register("negative_desc")}
            error={errors.negative_desc?.message}
          />
          <Textarea
            label="Neutral"
            {...register("neutral_desc")}
            error={errors.neutral_desc?.message}
          />
        </Card>

        <Card className="space-y-4">
          <div>
            <h3 className="font-medium">Importance levels (highest first)</h3>
            <p className="text-sm text-muted">
              Describe what kind of mail belongs in each level. Alerts send a
              notification; the fallback is used when the AI is unsure.
            </p>
          </div>

          {fields.map((field, index) => (
            <div
              key={field.id}
              className="space-y-3 rounded-lg border border-border bg-bg p-4"
            >
              <div className="flex flex-wrap items-end gap-3">
                <div className="min-w-40 flex-1">
                  <Input
                    label={`Level ${index + 1} name`}
                    {...register(`levels.${index}.name`)}
                    error={errors.levels?.[index]?.name?.message}
                  />
                </div>

                <label className="text-sm">
                  Colour
                  <input
                    type="color"
                    className="ml-1 h-8 w-10 rounded border border-border bg-bg"
                    {...register(`levels.${index}.color`)}
                  />
                </label>

                <label className="flex items-center gap-1.5 text-sm">
                  <input
                    type="checkbox"
                    {...register(`levels.${index}.notify`)}
                  />
                  Alert me
                </label>

                <label className="flex items-center gap-1.5 text-sm">
                  <input
                    type="radio"
                    checked={Boolean(levels[index]?.is_default)}
                    onChange={() => setDefault(index)}
                  />
                  Fallback
                </label>

                {!readOnly && (
                  <div className="flex gap-1">
                    <button
                      type="button"
                      disabled={index === 0}
                      onClick={() => move(index, index - 1)}
                      className="rounded p-1.5 hover:bg-surface disabled:opacity-30"
                      aria-label="Move up"
                    >
                      <ArrowUp className="h-4 w-4" />
                    </button>

                    <button
                      type="button"
                      disabled={index === fields.length - 1}
                      onClick={() => move(index, index + 1)}
                      className="rounded p-1.5 hover:bg-surface disabled:opacity-30"
                      aria-label="Move down"
                    >
                      <ArrowDown className="h-4 w-4" />
                    </button>

                    <button
                      type="button"
                      disabled={fields.length <= 2}
                      onClick={() => remove(index)}
                      className="rounded p-1.5 text-red-500 hover:bg-surface disabled:opacity-30"
                      aria-label="Remove level"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                )}
              </div>

              <Textarea
                label="Which mails belong here?"
                rows={3}
                {...register(`levels.${index}.description`)}
                error={errors.levels?.[index]?.description?.message}
              />
            </div>
          ))}

          {errors.levels?.message && (
            <p className="text-xs text-red-500">{errors.levels.message}</p>
          )}
          {errors.levels?.root?.message && (
            <p className="text-xs text-red-500">
              {errors.levels.root.message}
            </p>
          )}

          {!readOnly && fields.length < maxLevels && (
            <Button
              type="button"
              variant="outline"
              onClick={() => append(NEW_LEVEL)}
            >
              <Plus className="h-4 w-4" />
              Add level
            </Button>
          )}
        </Card>

      </fieldset>

      {validationMessage && !readOnly && (
        <p role="alert" className="text-sm text-red-500">
          {validationMessage}
        </p>
      )}

      {!readOnly && (
        <Button type="submit" loading={busy}>
          {submitLabel}
        </Button>
      )}
    </form>
  );
} 
