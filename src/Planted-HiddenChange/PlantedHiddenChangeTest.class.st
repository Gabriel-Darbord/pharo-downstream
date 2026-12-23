"
My package replaces a method that the planted change rewrites, so the change does not reach me. `evaluation/planted.json` says what the tool must report about me.

```smalltalk
PlantedHiddenChangeTest suite run
```
"
Class {
	#name : 'PlantedHiddenChangeTest',
	#superclass : 'TestCase',
	#category : 'Planted-HiddenChange',
	#package : 'Planted-HiddenChange'
}

{ #category : 'tests' }
PlantedHiddenChangeTest >> testCurrency [

	self assert: PlantedRate new currency equals: 'yen'
]
