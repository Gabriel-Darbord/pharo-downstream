"
I use `PlantedLetter`, which has a method that the planted change adds to its superclass. `evaluation/planted.json` says what the tool must report about me.

```smalltalk
PlantedOverrideTest suite run
```
"
Class {
	#name : 'PlantedOverrideTest',
	#superclass : 'TestCase',
	#category : 'Planted-Override',
	#package : 'Planted-Override'
}

{ #category : 'tests' }
PlantedOverrideTest >> testPrinted [

	self assert: PlantedLetter new printed equals: 'Document: no title'
]

{ #category : 'tests' }
PlantedOverrideTest >> testSummary [

	self assert: PlantedLetter new summary equals: 2
]
