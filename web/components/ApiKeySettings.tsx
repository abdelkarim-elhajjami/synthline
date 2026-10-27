"use client"

import { useState } from 'react';
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
    Dialog,
    DialogContent,
    DialogDescription,
    DialogFooter,
    DialogHeader,
    DialogTitle,
    DialogTrigger,
} from "@/components/ui/dialog";
import { Key } from "lucide-react";
import { useSynthline } from '@/context/SynthlineContext';

export function ApiKeySettings() {
    const { apiKeys, setApiKeys, isGenerating, isOptimizingPrompts } = useSynthline();
    const [isOpen, setIsOpen] = useState(false);
    const [localKeys, setLocalKeys] = useState(apiKeys);

    const handleOpenChange = (open: boolean) => {
        if (open) {
            setLocalKeys(apiKeys);
        }
        setIsOpen(open);
    };

    const handleSave = () => {
        setApiKeys(localKeys);
        setIsOpen(false);
    };

    return (
        <Dialog open={isOpen} onOpenChange={handleOpenChange}>
            <DialogTrigger asChild>
                <Button
                    variant="outline"
                    className="elegant-input text-[var(--ink)] hover:border-[var(--navy)] hover:bg-[var(--pale)] gap-2"
                    disabled={isGenerating || isOptimizingPrompts}
                    title="Set API keys"
                >
                    <Key className="h-4 w-4" />
                    <span className="hidden sm:inline">API keys</span>
                </Button>
            </DialogTrigger>
            <DialogContent className="bg-white border-[var(--line)] sm:max-w-[425px]">
                <DialogHeader>
                    <DialogTitle className="flex items-center gap-2 text-[var(--ink)]">
                        <Key className="h-5 w-5 text-[var(--navy)]" />
                        API keys
                    </DialogTitle>
                    <DialogDescription className="text-[var(--ink-muted)]">
                        Provide your own API keys. They are stored only in your browser&apos;s memory for this session.
                    </DialogDescription>
                </DialogHeader>
                <div className="grid gap-4 py-4">
                    <div className="space-y-2">
                        <Label htmlFor="openai" className="text-[var(--ink)]">
                            OpenAI API Key
                        </Label>
                        <Input
                            id="openai"
                            type="password"
                            placeholder="sk-..."
                            className="elegant-input"
                            value={localKeys.openai || ''}
                            onChange={(e) => setLocalKeys({ ...localKeys, openai: e.target.value })}
                        />
                    </div>

                    <div className="space-y-2">
                        <Label htmlFor="openrouter" className="text-[var(--ink)]">
                            OpenRouter API Key
                        </Label>
                        <Input
                            id="openrouter"
                            type="password"
                            placeholder="sk-or-..."
                            className="elegant-input"
                            value={localKeys.openrouter || ''}
                            onChange={(e) => setLocalKeys({ ...localKeys, openrouter: e.target.value })}
                        />
                    </div>
                </div>

                <DialogFooter>
                    <Button variant="ghost" onClick={() => setIsOpen(false)} className="text-[var(--ink-muted)]">Cancel</Button>
                    <Button type="submit" onClick={handleSave} className="elegant-button">Save</Button>
                </DialogFooter>
            </DialogContent>
        </Dialog>
    );
}
