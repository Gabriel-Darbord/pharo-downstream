"
I expect the answer that a method had before the planted change. `evaluation/planted.json` says what the tool must report about me.

```smalltalk
PlantedChangedAnswerTest suite run
```
"
Class {
	#name : 'PlantedChangedAnswerTest',
	#superclass : 'TestCase',
	#category : 'Planted-ChangedAnswer',
	#package : 'Planted-ChangedAnswer'
}

{ #category : 'tests' }
PlantedChangedAnswerTest >> testTax [

	self assert: 200 * PlantedRate new percent / 100 equals: 40
]
